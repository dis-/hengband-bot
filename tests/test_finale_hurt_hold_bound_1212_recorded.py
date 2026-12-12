"""A hurt target in the finale's stalemate: the teleport away and repeat, not a hold without end
(coordinator 2026-12-12, after n1-e life-010, Angband 100F, 2026-12-12 14:13:05,
stall:angband-finale:hold).

The stalemate's *Destruction* (owner 2026-11-24) is cast only on an unhurt target
(「まだ被害を与えていない今なら損が無い」); a hurt one was refused and the battle held with no bound
(tests/test_n1e_010_finale_hold_stall_1212_recorded.py named the case "left unbounded").  Now the
refused boards are counted (angband_finale_battle ``_hurt_hold_key``, one per game turn, started
again when the target moves more than one cell from where the count began, cleared by a step, a
melt, a close-in, a stand, a Rocket or a teleport) and at ``STALEMATE_BOARDS`` of them in a row the
owner's 「テレポートで離脱して繰り返す」 (2026-11-20) answers with the battle's own teleport (the
recovery to the full HP after it, 2026-11-26).

Fixtures (open-loop, tests/support/finale_416, the DECLARED state of the tests they come from):
- finale-hold-stall-n1e-010-1212: the n1-e pocket at (33,43), no wait cell (the stalemate's
  *Destruction* is asked at once at the bound), DECLARED CONSTRUCTED: the Serpent's health band
  "wounded" on every board (as test_n1e_010's hurt case).  Only the boards up to 150 game turns
  after the last melt are replayed (the pins are all inside them).
- finale-stalemate-destruction-n1c-221-1124: the outflank's wait cell (59,45), DECLARED
  RECONSTRUCTED the restored battle of tests/test_finale_stalemate_destruction_1124_recorded.py,
  DECLARED CONSTRUCTED the Serpent "lightly_wounded" (as that test's hurt case).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import unittest

from hengbot import angband_finale_battle
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT
from tests import test_finale_stalemate_destruction_1124_recorded as wait_cell
from tests import test_n1e_010_finale_hold_stall_1212_recorded as pocket

BOUND = angband_finale_battle.STALEMATE_BOARDS
HOLD = angband_finale_battle.HOLD_REASON
TELEPORT = angband_finale_battle.TELEPORT_REASON
STALEMATE_BOARD = pocket.CAST  # the pocket's stalemate board (the 10th held board after the last melt)
MOVED = 7302252             # DECLARED CONSTRUCTED: the Serpent shown 3 cells east, (25,46)


def _pocket_boards(*, moved: bool = False):
    boards = [raw for raw in finale_416.boards(pocket.FIXTURE)
              if raw.get("turn", 0) <= pocket.LAST_MELT + 150]
    for raw in boards:
        for monster in raw.get("detected_monsters") or ():
            if monster.get("race_id") == pocket.SERPENT:
                monster["health"] = "wounded"
                if moved and raw.get("turn") == MOVED:
                    monster["x"] = 46
    return boards


def _drive_pocket(monrace, boards):
    escapes = {}

    def prepare(policy, board):
        pocket.prepare(policy, board)
        held = getattr(policy, angband_finale_battle.MEMORY, None)
        if held is not None and held.escape is not None:
            escapes.setdefault(held.escape["turn"], held.escape)

    rows = finale_416.drive(boards, monrace, prepare=prepare)
    return [row for row in rows if row[0] > pocket.LAST_MELT], escapes


def _teleported(row) -> bool:
    """The scroll (``TELEPORT_REASON``) or the absorbed staff (``TELEPORT_STAFF_REASON``)."""
    return (row[3] or "").startswith(TELEPORT)


def _first_teleport(rows):
    return next((n for n, row in enumerate(rows) if _teleported(row)), None)


class FinaleHurtHoldBound1212RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.rows, cls.escapes = _drive_pocket(monrace, _pocket_boards())
        cls.moved_rows, _ = _drive_pocket(monrace, _pocket_boards(moved=True))
        hurt = wait_cell._hurt(finale_416.boards(wait_cell.FIXTURE))
        cls.wait_rows, cls.wait_battle = wait_cell._drive(monrace, copy.deepcopy(hurt))

    def test_the_hurt_stalemate_teleports_after_the_bound(self):
        """Pin 1: the pocket with the Serpent hurt -- the stalemate at the 10th held board refuses
        the *Destruction*, and the tenth refused board reads the Teleportation (not a hold).  The
        escape's record names the rule."""
        first = _first_teleport(self.rows)
        self.assertIsNotNone(first, self.rows[:40])
        turn, cell, key, _reason, phase, _seen, target = self.rows[first]
        self.assertEqual(cell, pocket.HELD_AT)
        self.assertIsNotNone(target)
        self.assertEqual(phase, angband_finale_battle.RECOVER)  # the heal to the full HP next
        self.assertTrue(key, self.rows[first])
        refused = [row for row in self.rows[:first] if row[0] >= STALEMATE_BOARD and row[3] == HOLD]
        self.assertEqual(len(refused), BOUND - 1, self.rows[:first])
        self.assertIn("stalemate-hurt", self.escapes[turn]["rules"], self.escapes)
        # Every board before it is the hold, but for the resistance potion (``_fight_key``'s own).
        self.assertEqual({row[3] for row in self.rows[:first]},
                         {HOLD, angband_finale_battle.RESIST_REASON}, self.rows[:first])

    def test_below_the_bound_the_hurt_stalemate_holds(self):
        """Pin 2: fewer than ``STALEMATE_BOARDS`` refused boards -- the hold, no teleport."""
        first = _first_teleport(self.rows)
        self.assertIsNotNone(first, self.rows[:40])
        before = [row for row in self.rows[:first] if row[0] >= STALEMATE_BOARD]
        self.assertTrue(before)
        self.assertFalse([row for row in before if _teleported(row)], before)
        self.assertEqual(self.rows[first - 1][3], HOLD, self.rows[:first])

    def test_the_target_moving_on_starts_the_count_again(self):
        """Pin 3: DECLARED CONSTRUCTED, the Serpent shown three cells east on one board (more than
        one cell from where the count began) -- the count starts again: no teleport on the
        ``STALEMATE_BOARDS`` - 1 boards after it, and the teleport ``STALEMATE_BOARDS`` boards
        after the Serpent is back."""
        moved = next(n for n, row in enumerate(self.moved_rows) if row[0] == MOVED)
        first = _first_teleport(self.moved_rows)
        self.assertIsNotNone(first, self.moved_rows[:60])
        self.assertGreater(self.moved_rows[first][0], self.rows[_first_teleport(self.rows)][0])
        self.assertGreaterEqual(first - moved, BOUND, self.moved_rows[moved:first + 1])
        self.assertEqual({row[3] for row in self.moved_rows[moved:first]}, {HOLD},
                         self.moved_rows[moved:first + 1])

    def test_the_wait_cell_teleports_after_the_refused_destruction(self):
        """Pin 4: the outflank's wait cell with the Serpent hurt -- the wait past
        ``OUTFLANK_WAIT_GAME_TURNS``, then the refused *Destruction*, then at the bound the
        teleport from the wait cell (the recorded run held there to the halt)."""
        first = _first_teleport(self.wait_rows)
        self.assertIsNotNone(first, [row[:4] for row in self.wait_rows[-20:]])
        turn, cell = self.wait_rows[first][:2]
        self.assertEqual(cell, wait_cell.WAIT_CELL)
        self.assertGreaterEqual(turn - wait_cell.ARRIVAL,
                                angband_finale_battle.OUTFLANK_WAIT_GAME_TURNS)
        self.assertLess(turn, wait_cell.HALT)
        # The boards on the wait cell before it are holds, the last BOUND - 1 of them refused.
        held = [row for row in self.wait_rows[:first] if row[1] == wait_cell.WAIT_CELL]
        self.assertGreaterEqual(len(held), BOUND - 1)
        self.assertEqual({row[3] for row in held[-(BOUND - 1):]}, {HOLD}, held[-BOUND:])
        refused = [row for row in held if row[0] - wait_cell.ARRIVAL
                   >= angband_finale_battle.OUTFLANK_WAIT_GAME_TURNS]
        self.assertEqual(len(refused), BOUND - 1, held[-BOUND:])
        self.assertFalse([row for row in self.wait_rows
                          if (row[3] or "").startswith(wait_cell.STALEMATE)], self.wait_rows[-5:])


if __name__ == "__main__":
    unittest.main()
