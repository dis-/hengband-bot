"""With no usable stand and the shown target pressing against permanent rock, the stalemate's
*Destruction* answers, not a hold without end (n1-e life-010, Angband 100F, 2026-12-12 14:13:05,
stall:angband-finale:hold).

n1-e life-010 (Magic-Eater, Lv50, HP 1103) fought the Serpent of Chaos on 100F.  After the escape
at turn 7302160 (hp-below-800 + crowded) it healed, walked the stand walk and melted east to west
along row 33 into (33,43), turn 7302196: a two-cell pocket ((33,42) melted at 7302208) under the
permanent rock of row 32, the earthquake of 7302186 having walled its east side again (quartz at
(33,44)).  The Serpent, shown by telepathy 8 north at (25,42)/(25,43), unhurt, stepped back and
forth against that rock (KILL_WALL melts no permanent wall, MonraceDefinitions id 862); Draugluin
(id 840: S_MONSTERS, S_HOUND, a strong summoner, ``shunned``) beside it at (26,39)/(26,40) kept
every stand on its rays in his line (no_stand "rays=9 refused=0 exposed=8 unreached=1 reach=2"),
no step closed in, no map was asked (one of 7302111 covered the player), and the stalemate
(``_stalemate_key``) asked only for a target with no stand shown on any ray: ``_fight_key`` held
with '5' about 1000 boards.

Coordinator 2026-12-12: the stalemate also holds with stands shown but none usable
(``_choose_stand`` None) while the target stays within one cell of where the count began; the
*Destruction*'s own rules decide (unhurt: cast with the Serpent in the circle; hurt: refused, and
after ``STALEMATE_BOARDS`` refused boards the teleport, coordinator 2026-12-12).

Fixture finale-hold-stall-n1e-010-1212 (tests/extract_n1e_010_finale_hold_stall_1212_fixture.py):
every player_turn board of that 100F floor from its first board to the halt, replayed open-loop
(tests/support/finale_416: DECLARED RECONSTRUCTED device lists and expedition mark; DECLARED, as
test_finale_hold_loop_1124_recorded: the expedition's Restore Mana count held at 0, the Stone to
Mud uses counted per wall, sealed_pocket ``worn_out``, and the battle's last melt,
``Battle.melt_aim``, cleared on every board -- the open-loop replay's melts never change the
recorded boards).  The replay is open-loop: the recorded boards never show the *Destruction*'s
effect, so the count starts again and the cast repeats on the later boards.
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest

from hengbot import angband_finale, angband_finale_battle, sealed_pocket
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-hold-stall-n1e-010-1212.jsonl.gz"
HELD_AT = (33, 43)
HOLD_FROM = 7302198   # the first recorded hold on (33,43)
LAST_MELT = 7302208   # the battle's last move on the cell before the holds (the melt of (33,42))
CAST = 7302235        # the stalemate's *Destruction*: the 10th held board after that melt
HALT = 7303270
SERPENT = 862
HOLD = angband_finale_battle.HOLD_REASON
STALEMATE = angband_finale_battle.STALEMATE_SUFFIX


def prepare(policy, board):
    angband_finale.memory(policy).restore_mana_used = 0
    sealed_pocket._memory(policy, board).uses.clear()
    held = getattr(policy, angband_finale_battle.MEMORY, None)
    if held is not None:
        held.melt_aim = None  # as the uses: the replay's melts change nothing


def replay(*, hurt: bool = False):
    """(turn, (y, x), key, reason, phase, last_seen, target cell) of the pocket's boards."""
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    boards = finale_416.boards(FIXTURE)
    if hurt:
        for raw in boards:
            for monster in raw.get("detected_monsters") or ():
                if monster.get("race_id") == SERPENT:
                    monster["health"] = "wounded"
    rows = finale_416.drive(boards, monrace, prepare=prepare)
    return rows, [row for row in rows if row[0] >= HOLD_FROM and row[1] == HELD_AT]


def stalemate(row) -> bool:
    return STALEMATE in (row[3] or "")


class N1e010FinaleHoldStall1212RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.held = replay()

    def test_the_record(self):
        """The recorded pocket: the player on (33,43) from 7302198 to the halt, the Serpent shown
        on every board there."""
        self.assertEqual(self.rows[-1][0], HALT)
        self.assertEqual(self.held[0][0], HOLD_FROM)
        self.assertEqual(self.held[-1][0], HALT)
        self.assertGreater(len(self.held), 400)
        self.assertTrue(all(row[6] in ((25, 42), (25, 43)) for row in self.held), self.held[:5])

    def test_the_stalemate_destruction_ends_the_wait(self):
        """After the last melt the battle holds ``STALEMATE_BOARDS`` - 1 boards, and the tenth
        casts the stalemate's *Destruction* (the Serpent unhurt, in the sure radius)."""
        cast = next((row for row in self.held if stalemate(row)), None)
        self.assertIsNotNone(cast, self.held[:40])
        self.assertEqual(cast[0], CAST, self.held[:40])
        between = [row for row in self.held if LAST_MELT < row[0] < CAST]
        self.assertEqual({row[3] for row in between}, {HOLD}, between)
        self.assertEqual(len(between), angband_finale_battle.STALEMATE_BOARDS - 1, between)
        # Never a run of holds longer than the stalemate's count on the cell (the open-loop boards
        # never show the cast, so it repeats).
        run = longest = 0
        for row in self.held:
            run = run + 1 if row[3] == HOLD else 0
            longest = max(longest, run)
        self.assertLessEqual(longest, angband_finale_battle.STALEMATE_BOARDS, self.held[:60])

    def test_a_hurt_target_is_not_taken_in_and_the_hold_ends(self):
        """DECLARED CONSTRUCTED: the Serpent's health band read "wounded" on every board.  The
        stalemate's *Destruction* is refused for a hurt target (owner 2026-11-24
        「まだ被害を与えていない今なら損が無い」); the refused holds end in the teleport
        (coordinator 2026-12-12, ``_hurt_hold_key``; the bound is pinned in
        tests/test_finale_hurt_hold_bound_1212_recorded.py)."""
        _rows, held = replay(hurt=True)
        self.assertFalse([row for row in held if stalemate(row)], held[:40])
        self.assertTrue([row for row in held
                         if (row[3] or "").startswith(angband_finale_battle.TELEPORT_REASON)],
                        held[:60])


if __name__ == "__main__":
    unittest.main()
