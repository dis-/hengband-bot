"""n1-d life-013's two finale stops on Angband 99F (coordinator 2026-12-18, loop-detected).

n1-d life-013 (Zombie Magic-Eater CL50, HP 1153, build bot-69442cb1d) fought Oberon on 99F:

* 11:23:36 (turns 5816215-5816411): after the map (me-power:sealed-pocket:map-area) the stand walk
  alone alternated (12,27)<->(11,28), then (10,28)<->(11,29).  Oberon, shown by telepathy, paced
  (18,29)<->(18,30).  The stand drawn for him was a cell the board did not open -- the way around
  (``_around_way``) reaches it through unshown ground -- and ``_stand_key`` redrew every held stand
  that was not open: (18,47) for (18,29), (18,48) for (18,30), and the way around to each began
  with the other's step.
* 11:26:31 (turns 5817504-5817706): the approach '1' at (21,61) and the stand walk '9' at (22,60),
  Oberon shown at (14,55).  Live drew the stand (14,60) (not open) at (22,60), and at (21,61) the
  same redraw dropped it (the decision row: stand None, then the approach).

The owner of the destination is the held stand; whether a cell may be one is one test,
``_stand_cell`` (``_candidates`` draws by it, ``_stand_key`` keeps a held stand by it).

Recorded: the capture's snapshot rings (C:/hengband-backups/state-logs/
n1d-013-99f-stand-walk-loop-20261218/capture.tar and capture-1126.tar, state.jsonl.gz), 83 boards
each, replayed open-loop (tests/support/finale_416).  DECLARED as test_n1b_427_finale_oscillation:
the Stone to Mud uses and the battle's last melt cleared on every board.  DECLARED RECONSTRUCTED
from the decision record of 11:26: on the board 5817704 the stand live held after 5817701,
(14,60) for Oberon at (14,55); the revert's redraw at (21,61) answers no stand there, as live's did
(the open-loop replay's earlier boards are not live's, so its own redraw finds one).
"""
import tests  # noqa: F401 -- isolate live runtime files

import sys
import unittest
from unittest import mock

from hengbot import angband_finale, angband_finale_battle, sealed_pocket
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

PACE = "finale-stand-walk-n1d-013-1123.jsonl.gz"
PACE_FROM = 5816389       # Oberon first shown at (18,30): the pacing begins
PACE_STAND = (18, 47)     # drawn for (18,29) on 5816383
SHORT = "finale-stand-walk-n1d-013-1126.jsonl.gz"
SHORT_BOARD = 5817704     # (21,61): live's approach after the stand walk from (22,60)
SHORT_STAND = ((14, 60), (14, 55), (0, 1), 5)  # live's stand after 5817701

_STAND_CELL = angband_finale_battle._stand_cell


def _main_stand_cell(policy, snapshot, cell, *, unshown):
    """main (69442cb1d): a held stand was kept only while open."""
    if sys._getframe(1).f_code.co_name == "_stand_key":
        return angband_finale_battle._open(angband_finale_battle._grid(snapshot, cell))
    return _STAND_CELL(policy, snapshot, cell, unshown=unshown)


def replay(name, *, declared=None, revert=False):
    """(rows, the held stand's cell before each decision by turn)."""
    held_before = {}

    def prepare(policy, board):
        angband_finale.memory(policy).restore_mana_used = 0
        sealed_pocket._memory(policy, board).uses.clear()
        held = getattr(policy, angband_finale_battle.MEMORY, None)
        if held is None:
            return
        held.melt_aim = None
        if declared is not None:
            declared(held, board)
        held_before[board.turn] = held.stand.cell if held.stand is not None else None

    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    patches = [mock.patch.object(angband_finale_battle, "_stand_cell", _main_stand_cell)] if revert else []
    for patch in patches:
        patch.start()
    try:
        rows = finale_416.drive(finale_416.boards(name), monrace, prepare=prepare)
    finally:
        for patch in patches:
            patch.stop()
    return rows, held_before


def _short_declared(revert):
    def declared(held, board):
        if board.turn == SHORT_BOARD:
            held.stand = angband_finale_battle.Stand(*SHORT_STAND)
    return declared


class N1d013FinaleStandWalk1218RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pace = replay(PACE)
        cls.pace_main = replay(PACE, revert=True)

    def test_the_pacing_keeps_one_stand(self):
        rows, held = self.pace
        tail = [row for row in rows if row[0] >= PACE_FROM]
        self.assertEqual({row[6] for row in tail[:-1]}, {(18, 29), (18, 30)})
        stands = {held[row[0]] for row in tail if row[0] > PACE_FROM}
        self.assertEqual(stands, {PACE_STAND}, tail)
        self.assertTrue(all(row[3] != angband_finale_battle.APPROACH_REASON for row in tail))

    def test_main_redraws_the_stand_with_the_pacing(self):
        rows, held = self.pace_main
        stands = {held[row[0]] for row in rows if row[0] > PACE_FROM}
        self.assertEqual(stands, {(18, 47), (18, 48)})

    def test_the_held_short_stand_is_walked_not_dropped(self):
        def drop_at_21_61(original):
            def choose(policy, snapshot, aim):
                if snapshot.turn == SHORT_BOARD:
                    return None  # DECLARED: live's redraw at (21,61) found no stand
                return original(policy, snapshot, aim)
            return choose

        results = {}
        for revert in (False, True):
            original = angband_finale_battle._choose_stand
            with mock.patch.object(angband_finale_battle, "_choose_stand", drop_at_21_61(original)):
                rows, _held = replay(SHORT, declared=_short_declared(revert), revert=revert)
            results[revert] = next(row for row in rows if row[0] == SHORT_BOARD)
        self.assertEqual(results[False][1], (21, 61))
        self.assertNotEqual(results[False][3], angband_finale_battle.APPROACH_REASON, results)
        self.assertEqual(results[True][3], angband_finale_battle.APPROACH_REASON, results)


if __name__ == "__main__":
    unittest.main()
