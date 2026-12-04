"""The battle's stand owns the walk while it is held: no close-in steps off it (n1-b life-427,
Angband 99F, 2026-12-04 18:08:36, livelock-exhausted then loop-detected).

n1-b life-427 (Klackon Magic-Eater, Lv50, HP 988) on Angband 99F, Oberon (race 860) shown by
telepathy at (10,14) in the dark beyond a row of walls.  The stand (10,25) on his row, 11 away:
its first wall (10,19) a grid the board did not show.  On the stand the melt was refused there
(sealed_pocket ``opens`` asks a known grid), ``_stand_key`` answered None but kept the stand, and
``_fight_key``'s close-in (``_close_in_key``) stepped '7' to (9,24); on the next board the stand
walk stepped '3' back to (10,25).  The livelock guard broke it with a Teleportation scroll each
time (``livelock:teleport-explore``: all 39 of the floor's 40 scrolls, the first at turn
13068500), and the stand walk walked back from the landing (the long stand-walk treks of the
record), until the guard had no scroll left.

Now the stand is the one owner of the destination while held (``_stand_key`` answers for it or
drops it), and the battle's melt aims at a grid the board does not show (``_battle_melt``
``unshown``: the battle's plans count such a grid as a wall to melt).

Fixture finale-oscillation-n1b-427-1204: every player_turn board of that 99F floor, turns
13068395-13074519 (2412 boards, ``_same`` rows as tests/support/finale_416 ``boards`` expands
them), replayed open-loop (tests/support/finale_416: DECLARED RECONSTRUCTED device lists and
expedition mark; DECLARED, as test_finale_hold_loop_1124_recorded: the expedition's Restore Mana
count held at 0, and the Stone to Mud uses counted per wall, sealed_pocket ``worn_out``, and the
battle's last melt, ``Battle.melt_aim``, cleared on every board -- the open-loop replay's melts
never change the recorded boards, which would read each as one that changed nothing).
DECLARED RECONSTRUCTED from the decision record (decision-tail.jsonl ``angband_finale.battle``):
from FROM on, the stand live held on every board of the halt's stretch, (10,25) drawn for
Oberon at (10,14) -- the open-loop replay's own walks never land, so the stand it draws earlier
on the floor is not live's.
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest

from hengbot import angband_finale, angband_finale_battle, sealed_pocket
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-oscillation-n1b-427-1204.jsonl.gz"
STAND, OFF = (10, 25), (9, 24)   # the two squares of the halt's alternation
OBERON = (10, 14)
FROM = 13074488   # the halt's last stretch: Oberon shown again, the walk to the stand
HALT = 13074519


def prepare(policy, board):
    angband_finale.memory(policy).restore_mana_used = 0
    sealed_pocket._memory(policy, board).uses.clear()
    held = getattr(policy, angband_finale_battle.MEMORY, None)
    if held is not None:
        held.melt_aim = None  # as the uses: the replay's melts change nothing
        if board.turn >= FROM and (held.stand is None or held.stand.cell != STAND):
            held.stand = angband_finale_battle.Stand(STAND, OBERON, (0, 1), 11)


def replay():
    """(turn, (y, x), key, reason, phase, last_seen, target cell) of every board."""
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    return finale_416.drive(finale_416.boards(FIXTURE), monrace, prepare=prepare)


class N1b427FinaleOscillation1204RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()
        cls.tail = [row for row in cls.rows if FROM <= row[0] <= HALT]

    def test_the_record(self):
        # The recorded boards: Oberon at (10,14) on the halt's stretch, the player on the two
        # squares of the alternation on its last five boards.
        self.assertEqual(self.rows[-1][0], HALT)
        self.assertTrue(all(row[6] == OBERON for row in self.tail), self.tail)
        self.assertEqual([row[1] for row in self.tail[-5:]], [STAND, OFF, STAND, OFF, STAND])

    def test_on_the_stand_the_wall_is_melted_not_stepped_off(self):
        on_stand = [row for row in self.tail if row[1] == STAND]
        self.assertEqual(len(on_stand), 3)
        for row in on_stand:
            self.assertTrue(row[3].startswith(angband_finale_battle.MELT_REASON), self.tail)
            # Aimed west along Oberon's row: the direction key of the melt is '4'.
            self.assertTrue(row[2].endswith("4"), self.tail)

    def test_off_the_stand_the_walk_goes_back_to_it(self):
        # (9,24) is where live's close-in had stepped: the stand walk's step back is the stand's
        # own destination, the one owner's.
        off = [row for row in self.tail if row[1] == OFF]
        self.assertEqual(len(off), 2)
        self.assertTrue(all(row[3] == angband_finale_battle.STAND_WALK_REASON and row[2] == "3"
                            for row in off), self.tail)

    def test_no_approach_and_no_livelock_on_the_floor(self):
        # Oberon shown, a stand held: the battle's close-in never answered beside its stand walk,
        # and no livelock rung (teleport-explore, exhausted) answered on the whole floor.
        self.assertEqual([row for row in self.tail
                          if row[3] == angband_finale_battle.APPROACH_REASON], [], self.tail)
        self.assertEqual([row for row in self.rows if (row[3] or "").startswith("livelock:")], [])


if __name__ == "__main__":
    unittest.main()
