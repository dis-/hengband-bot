"""The finale battle recalls once no healing potion of either kind is left (n1-e life-035, Angband
100F, 2026-12-31 04:12-04:15, death).

n1-e life-035 (Zombie Magic-Eater, Lv50, max HP 1128) came down with 29 Potions of Healing and 16
*Healing*.  The last Healing went at turn 7053907, the last *Healing* at 7055319; absorbed
Teleportation charges were left, so no recall case held, and the battle teleported and walked back
to the Serpent of Chaos with nothing to heal by until it died at 7056354, 1035 game turns later
(Word of Recall takes 150-350).  It had no absorbed Healing.

Now (supervisor 2026-12-31): ``heals_out`` is a recall case, read like ``teleports_out``.

Fixture finale-heals-out-n1e-035-1231 (tests/extract_n1e_035_heals_out_1231_fixture.py): three
windows of that floor, replayed open-loop (tests/support/finale_416); the potion counts are the
recorded packs'.  DECLARED RECONSTRUCTED: the device lists of the death capture stand for every
board (the snapshots carry none).  DECLARED CONSTRUCTED: the battle's phase is BATTLE on the first
board of a window (the arrival sweep had ended).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
import unittest
from unittest import mock

from hengbot import angband_finale, angband_finale_battle as battle
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-heals-out-n1e-035-1231.jsonl.gz"
LISTS = "finale-heals-out-n1e-035-1231-lists.json.gz"
LAST_DRINK = 7055319    # the last *Healing* drunk on this board
HIT = 7055731           # HP 881 -> 536, no healing potion carried
TOWARD = (battle.APPROACH_REASON, battle.STAND_WALK_REASON, battle.MELT_REASON,
          battle.OUTFLANK_REASON, battle.STALEMATE_WALK_REASON, "ranged:magic-eater-powerful")


class N1e035FinaleHealsOut1231RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.raw = finale_416.boards(FIXTURE)
        with gzip.open(finale_416.FIXTURES / LISTS, "rt", encoding="utf-8") as stream:
            cls.lists = json.load(stream)

    def window(self, first, last):
        return [row for row in self.raw if first <= row["turn"] <= last]

    def drive(self, rows):
        """The decisions, and the ``recall_why`` the battle recorded on the last one."""
        kept = {}

        def prepare(policy, board):
            kept["policy"] = policy
            held = battle.battle(policy, board)
            if held.phase == battle.SWEEP:
                held.phase = battle.BATTLE  # DECLARED CONSTRUCTED: the sweep ended before

        def lists(turn):
            return {kind: (turn, tuple(entry[1])) for kind, entry in self.lists.items()}

        with mock.patch.object(finale_416, "device_lists", lists):
            decided = finale_416.drive(rows, self.monrace, prepare=prepare)
        return decided, getattr(kept["policy"], battle.MEMORY).recall_why

    def heals(self, row):
        board = parse_snapshot(copy.deepcopy(row), self.monrace)
        return (angband_finale.carried(board, angband_finale.HEALING),
                angband_finale.carried(board, angband_finale.STAR_HEALING))

    def test_the_record(self):
        early, late = self.window(0, 7053665), self.window(7055728, 7055775)
        self.assertGreater(min(self.heals(row)[0] for row in early), 0)
        self.assertEqual({self.heals(row) for row in late}, {(0, 0)})
        self.assertEqual({row["player"]["recalling"] for row in self.raw}, {False})
        self.assertEqual(next(row["player"]["hp"] for row in late if row["turn"] == HIT), 536)

    def test_no_heal_left_below_800_recalls(self):
        """HP 536 with neither potion: the battle's Word of Recall (recorded: the teleport, then
        the detection, the walk and the melt back to the target)."""
        rows = self.window(HIT, 7055775)
        self.assertLess(max(row["player"]["hp"] for row in rows), 800)
        decided, why = self.drive(rows)
        self.assertEqual({row[3] for row in decided}, {battle.RECALL_REASON}, decided[:5])
        self.assertEqual(why, ("heals-out",))

    def test_the_first_board_after_the_last_drink_recalls(self):
        decided, _why = self.drive(self.window(7055317, 7055331))
        reasons = {row[0]: row[3] for row in decided}
        self.assertEqual(reasons[LAST_DRINK], battle.STAR_HEAL_REASON)
        after = [reason for turn, reason in reasons.items() if turn > LAST_DRINK]
        self.assertEqual(set(after), {battle.RECALL_REASON}, reasons)

    def test_with_heals_carried_the_fight_goes_on(self):
        """The window with Healing in the pack, HP 609 on it: no recall, the recorded teleport and
        the recorded heals."""
        decided, why = self.drive(self.window(0, 7053665))
        reasons = {row[0]: row[3] for row in decided}
        self.assertNotIn(battle.RECALL_REASON, reasons.values(), reasons)
        self.assertEqual(why, ())
        self.assertEqual(reasons[7053649], battle.TELEPORT_REASON)
        self.assertEqual(reasons[7053659], battle.HEAL_REASON)

    def test_the_countdown_is_the_leave_ladder(self):
        """While that recall counts down the hit below 800 still teleports, and nothing goes
        toward the target."""
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: ``recalling`` set (the record never read it)
        boards = copy.deepcopy(self.window(7055728, 7055775))
        for board in boards:
            board["player"]["recalling"] = True
        decided, _why = self.drive(boards)
        reasons = {row[0]: row[3] or "" for row in decided}
        self.assertTrue(reasons[HIT].startswith(battle.TELEPORT_REASON), reasons)
        self.assertEqual([row for row in decided if (row[3] or "").startswith(TOWARD)], [])


if __name__ == "__main__":
    unittest.main()
