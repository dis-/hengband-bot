"""After the escape the battle re-engages or decides the leave: no hold without end (n1-d life-008,
Angband 99F, 2026-12-12 00:09:45, stationary:exhausted:angband-finale:hold).

n1-d life-008 (Zombie Magic-Eater, Lv49, HP 1130) fought Oberon on 99F: at (6,64), Oberon at
(11,67), the Rocket, then his summons (an ancient gold dragon, a great hell wyrm, a celestial
dragon, a bile wyrm beside the player) and the teleport (turn 5892444, rules summon + crowded:
owner 2026-11-20 Q1 「召喚されたら HP に関係なく離れる」).  It landed at (2,160), healed to full,
detected, cast the clear *Destruction* at (6,111) and walked west toward the last-seen cell
(11,67) until (9,107), turn 5892631.  Fiona (女魔術師『フィオナ』, a strong non-target with spells,
known by detection) stood on (2,91)/(1,92) between the player and Oberon.  From there the walk's
every nearer cell was in her line of fire (line_of_fire ``cell_exposed``: an awake monster known
by detection, the remembered walls not stopping it), the greedy line (``_line_key``) had no step,
and ``_approach_key`` handed over to the wait out of her lines (``_out_of_line_key`` /
``_wait_key``): 1290 boards of angband-finale:hold with the full detection asked every
``SHUN_DETECT_EVERY`` (129 detections, Fiona shown on the same two cells, Oberon never), until the
absorbed detection gave out at 5895983 and 120 holds in a row reached the stationary bound.

Now the walk takes the way around her lines with Stone to Mud (``_around_way``, the way the stand
already takes around permanent rock), and where none is left it waits out of her lines for more
than ``SHUN_DETECT_EVERY`` boards and then decides the leave (``_shut_out_key``: Word of Recall,
``recall_permitted``'s ``shut_out``).

Fixture finale-hold-stall-n1d-008-1212 (tests/extract_n1d_008_finale_hold_stall_1212_fixture.py):
every player_turn board of that 99F floor from the arrival to the halt, replayed open-loop
(tests/support/finale_416: DECLARED RECONSTRUCTED device lists and expedition mark; DECLARED, as
test_finale_hold_loop_1124_recorded: the expedition's Restore Mana count held at 0, and the Stone
to Mud uses counted per wall, sealed_pocket ``worn_out``, and the battle's last melt,
``Battle.melt_aim``, cleared on every board -- the open-loop replay's melts never change the
recorded boards).
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest
from unittest import mock

from hengbot import angband_finale, angband_finale_battle, sealed_pocket
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-hold-stall-n1d-008-1212.jsonl.gz"
HELD_AT = (9, 107)
LAST_SEEN = (11, 67)
HOLD_FROM = 5892631   # the first recorded hold on (9,107)
HALT = 5896313
HOLD = angband_finale_battle.HOLD_REASON
DETECT = angband_finale_battle.DETECT_REASON
RECALL = angband_finale_battle.RECALL_REASON


def prepare(policy, board):
    angband_finale.memory(policy).restore_mana_used = 0
    sealed_pocket._memory(policy, board).uses.clear()
    held = getattr(policy, angband_finale_battle.MEMORY, None)
    if held is not None:
        held.melt_aim = None  # as the uses: the replay's melts change nothing


def replay():
    """(turn, (y, x), key, reason, phase, last_seen, target cell) of every board."""
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    return finale_416.drive(finale_416.boards(FIXTURE), monrace, prepare=prepare)


def stretch(rows):
    """The boards on the recorded hold's cell from its first hold on."""
    return [row for row in rows if row[0] >= HOLD_FROM and row[1] == HELD_AT]


def longest_wait(rows) -> int:
    """The longest run of boards answered by the hold or its detection."""
    longest = run = 0
    for row in rows:
        run = run + 1 if (row[3] or "").startswith((HOLD, DETECT)) else 0
        longest = max(longest, run)
    return longest


class N1d008FinaleHoldStall1212RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()
        cls.held = stretch(cls.rows)

    def test_the_record(self):
        self.assertEqual(self.rows[-1][0], HALT)
        self.assertGreater(len(self.held), 1000)
        self.assertTrue(all(row[6] is None for row in self.held), self.held[:5])
        self.assertEqual(self.held[0][5], LAST_SEEN)

    def test_the_way_around_is_taken_not_the_hold(self):
        """On the recorded cell the battle answers the walk around Fiona's lines (a step or a
        melt of ``_around_way``), never the hold."""
        reasons = {row[3] for row in self.held}
        self.assertNotIn(HOLD, reasons, sorted(reasons))
        self.assertTrue(all((row[3] or "").startswith((angband_finale_battle.APPROACH_REASON,
                                                      angband_finale_battle.MELT_REASON))
                            for row in self.held[:20]), self.held[:20])

    def test_with_no_way_around_the_leave_is_decided(self):
        """DECLARED CONSTRUCTED: the way around shut as well (``_around_way`` None on every
        board): the wait out of Fiona's lines lasts no more than ``SHUN_DETECT_EVERY`` boards
        before Word of Recall, ``recall_why`` naming it."""
        with mock.patch.object(angband_finale_battle, "_around_way", lambda *a, **k: None):
            rows = stretch(replay())
        recalls = [index for index, row in enumerate(rows) if row[3] == RECALL]
        self.assertTrue(recalls, rows[:30])
        # The greedy line's melts answer first (the recorded 5892631-33); the wait starts after.
        waited = next(index for index, row in enumerate(rows)
                      if (row[3] or "").startswith((HOLD, DETECT)))
        self.assertLessEqual(recalls[0] - waited, angband_finale_battle.SHUN_DETECT_EVERY + 1,
                             rows[:30])
        self.assertLessEqual(longest_wait(rows), angband_finale_battle.SHUN_DETECT_EVERY + 1)


if __name__ == "__main__":
    unittest.main()
