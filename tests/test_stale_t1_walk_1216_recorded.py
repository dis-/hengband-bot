"""n1-c life-239, Angband 90F, 2026-12-16 02:34: the walk to *Destruction* and the explore took turns
on two cells until ``stuck:deep-recall`` read Recall at full HP.

Owner 2026-12-14 (verbatim): 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、
無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」

Measured (decision rows of n1-b life-458, n1-c life-239, n1-d life-011 and n1-e life-012, 80F+,
2026-12-15 21:40 - 2026-12-16 02:20): 73 ``stuck:deep-recall`` reads; on 33 of them the last seven
decisions alternated the verdict ``deep-t1:destroy-walk`` (sensed-t1:approach-destruction) with
another rung's step (explore, seek-loot, seek-downstairs) between two or three cells, every T1 of
the walk's boards remembered and not shown; 20 followed a ``LEAVE``.

The board (tests/extract_stale_t1_walk_1216_fixture.py): the player at (43,71) and (42,70) in
turn.  『八岐大蛇』, the walk's subject (destruction_use ``reach_subject``), is remembered at (32,78),
14 and 13 cells off, but not shown: the telepathy proves it 21 or more away (deep_t1_verdict
``nearest_reading``).  At 14 the walk stepped to (42,70), a use cell of the remembered cell; there
the use refused it (destruction_use ``_threat_in_reach`` asks a shown monster), the verdict read
``PENDING`` and the explore stepped back.  The fix: a T1 whose remembered cell the board disproves
(deep_t1_verdict ``cell_disproved``) is no subject of that walk (deep_teleport ``_walk_step``).

DECLARED REPLAY: a fresh policy (tests.support.recorded ``_policy``) is given the visit's recorded
boards in order (``_with_grid_memory``, ``prime`` and the live per-decision observer of the 50F+ T1s,
t1_spell_range ``refresh_zone``); the verdict is asked on the last boards.  Not replayed: the power list (a separate record of
the stream), so the means of *Destruction* the live bot held (the absorbed power) is patched in
(``MEANS``); no board is changed.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport, destruction_use, t1_spell_range
from hengbot.model import game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "stale-t1-walk-1216" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
# The last four boards: the walk's step, the explore's, the walk's, the Recall's.
LAST = 4
ORIGINAL = deep_t1_verdict.cell_disproved


def _means():
    """The absorbed *Destruction* the live bot held (the power list is not replayed)."""
    return (mock.patch.object(destruction_use, "holds_means", return_value=True),
            mock.patch.object(destruction_use, "_absorbed_key", return_value="mXa"))


def _replay():
    directory = tempfile.TemporaryDirectory()
    policy = _policy(Path(directory.name), MONRACE)
    policy._skill_exp_request_inflight = True
    boards = CASE["boards"]
    tails = []
    patches = _means()
    for patch in patches:
        patch.start()
    try:
        for index, raw in enumerate(boards):
            snapshot = policy._with_grid_memory(parse_snapshot(raw, MONRACE))
            policy._begin_map_predicate_cache(snapshot)
            policy.prime(snapshot)
            # The live per-decision observer of the 50F+ T1s (the DEEP_T1 memory and its zone).
            t1_spell_range.refresh_zone(policy, snapshot)
            if index >= len(boards) - LAST:
                tails.append((copy.deepcopy(policy), snapshot))
    finally:
        for patch in patches:
            patch.stop()
    directory.cleanup()
    return tails


def _ask(policy, snapshot, *, disproved=ORIGINAL):
    """(verdict kind, the walk's step, the subject) on a copy of ``policy``."""
    probe = copy.deepcopy(policy)
    patches = (*_means(), mock.patch.object(deep_t1_verdict, "cell_disproved", side_effect=disproved))
    for patch in patches:
        patch.start()
    try:
        probe._begin_map_predicate_cache(snapshot)
        found = deep_t1_verdict.verdict(probe, snapshot)
        targets = list(found.targets) if found is not None else []
        step = deep_teleport._walk_step(probe, snapshot, targets) if targets else None
        subject = (destruction_use.reach_subject(probe, snapshot, targets,
                                                 destruction_use.walk_spared_race(probe, snapshot))
                   if targets else None)
        return (found.kind if found is not None else None), step, subject, probe
    finally:
        for patch in patches:
            patch.stop()


class StaleT1WalkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tails = _replay()

    def test_the_recorded_reasons_alternate(self):
        """The live rows of the last boards: the walk, the explore, the walk, the Recall."""
        reasons = [CASE["reasons"].get(str(snapshot.turn)) for _policy, snapshot in self.tails]
        self.assertEqual(reasons[-1], deep_teleport.STUCK_RECALL_REASON)
        self.assertEqual(reasons[0], reasons[2])
        self.assertNotEqual(reasons[1], reasons[2])

    def test_the_subject_is_disproved_on_every_board(self):
        """Board-derived: the subject's remembered distance is below the least the board proves."""
        for policy, snapshot in self.tails:
            _kind, _step, subject, probe = _ask(policy, snapshot, disproved=lambda *_: False)
            self.assertIsNotNone(subject)
            least, bound = deep_t1_verdict.nearest_reading(probe, snapshot, subject)
            self.assertIn(bound, (deep_t1_verdict.TELEPATHY, deep_t1_verdict.DETECTION))
            self.assertGreater(least, game_distance(subject.position, snapshot.player.position))
            self.assertTrue(ORIGINAL(probe, snapshot, subject))

    def test_no_walk_to_the_remembered_cell_and_one_verdict_on_both_cells(self):
        kinds = set()
        for policy, snapshot in self.tails:
            kind, step, _subject, _probe = _ask(policy, snapshot)
            self.assertIsNone(step, snapshot.turn)
            kinds.add(kind)
        self.assertEqual(kinds, {deep_t1_verdict.PENDING})

    def test_revert_proof_the_walk_and_the_pending_alternate(self):
        """Without ``cell_disproved`` (main before the fix): the walk on one cell, none on the other,
        the walk's step is the other cell."""
        rows = [(snapshot, *_ask(policy, snapshot, disproved=lambda *_: False))
                for policy, snapshot in self.tails]
        kinds = [row[1] for row in rows]
        self.assertEqual(set(kinds), {deep_t1_verdict.DESTROY, deep_t1_verdict.PENDING})
        cells = {row[0].player.position for row in rows}
        self.assertEqual(len(cells), 2)
        for snapshot, kind, step, _subject, _probe in rows:
            if kind == deep_t1_verdict.DESTROY:
                self.assertIn(step, cells - {snapshot.player.position})

    def test_the_threat_reading_is_unchanged(self):
        """The remembered T1s still act and still threaten as before (``threatens_now`` and the
        zone read the same bound); only the walk's subject changed."""
        for policy, snapshot in self.tails:
            probe = copy.deepcopy(policy)
            probe._begin_map_predicate_cache(snapshot)
            with _means()[0], _means()[1]:
                acting = t1_spell_range.acting_t1s(probe, snapshot)
                found = deep_t1_verdict.verdict(probe, snapshot)
            self.assertTrue(acting)
            self.assertEqual({monster.index for monster in found.acting},
                             {monster.index for monster in acting})


if __name__ == "__main__":
    unittest.main()
