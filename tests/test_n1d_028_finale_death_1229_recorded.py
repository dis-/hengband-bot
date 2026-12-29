"""n1-d life-028 (Magic-Eater, Angband 100F, 2026-12-29 03:20:52-53): the finale's stand walk entered
Morgoth's line of fire, onto a cell its weapon had just warned of.

Morgoth alone reads no tier (threat_tiers ``skipped`` "cost") though he cannot be won, so he was not
a strong non-target (angband_finale_battle ``shunned``): the stand (38,24) was drawn at 5806682 on
his own column beside the Serpent.  At 5806696 the warned step was answered 'y' (live '3y'): 10
Recall scrolls and the absorbed Teleportation in hand read as no movement supply left.

Fixture finale-death-n1d-028-1229 (tests/extract_n1d_028_finale_death_1229_fixture.py): the last 30-odd
boards, the device lists and absorption record saved at the death, the live decisions.  Open-loop
(tests/support/finale_416 ``drive``: each board is the recorded one whatever key was sent)."""
import tests  # noqa: F401 -- isolate live runtime files

import gzip
import json
import unittest

from hengbot import angband_finale_battle as battle
from hengbot import me_staff_sequence, threat_tiers
from hengbot.model import Position
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-death-n1d-028-1229.jsonl.gz"
MORGOTH = "冥王『モルゴス』"
LIVE_STAND_WALK = (5806682, 5806684, 5806686, 5806688)  # live '9' each, to the stand (38,24)
WARNED = 5806696  # live '3y'


class FinaleDeath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(finale_416.FIXTURES / FIXTURE, "rt", encoding="utf-8") as stream:
            cls.saved = json.loads(stream.readline())
        cls.live = {turn: (key, reason) for turn, reason, key in cls.saved["decisions"]}
        cls.seen = {}

        def prepare(policy, board):
            policy._me_device_lists = {kind: (turn, tuple(dict(row) for row in rows)) for
                                       kind, (turn, rows) in cls.saved["_me_device_lists"].items()}
            me_staff_sequence.state(policy).absorbed = dict(cls.saved["absorbed"])
            morgoth = [m for m in battle.others(board) if m.name == MORGOTH]
            cls.seen[board.turn] = (
                [threat_tiers.tiered(policy, board, [m], contact=True) for m in morgoth],
                bool(morgoth) and morgoth[0] in battle.shunned(policy, board),
                policy._warning_supplies_exhausted(board))

        cls.prepare = staticmethod(prepare)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.rows = {row[0]: row for row in finale_416.drive(
            finale_416.boards(FIXTURE), cls.monrace, prepare=prepare)}

    def test_the_record(self):
        self.assertEqual([self.live[turn][0] for turn in LIVE_STAND_WALK], ["9"] * 4)
        self.assertEqual(self.live[WARNED][0], "3y")
        for turn in LIVE_STAND_WALK:
            self.assertEqual([(r.tier, r.skipped) for r in self.seen[turn][0]], [(None, "cost")])

    def test_morgoth_is_a_strong_non_target(self):
        for turn in LIVE_STAND_WALK:
            self.assertTrue(self.seen[turn][1], turn)

    def test_the_walk_keeps_out_of_his_line(self):
        for turn in LIVE_STAND_WALK:
            self.assertNotEqual(self.rows[turn][2], "9", self.rows[turn])

    def test_the_warned_step_is_not_forced(self):
        self.assertFalse(self.seen[WARNED][2])
        for row in self.rows.values():
            self.assertFalse(row[2].endswith("y"), row)
            self.assertNotEqual(row[3], "warning:blocked-step", row)

    def test_the_walk_goes_round_a_warned_cell(self):
        """DECLARED CONSTRUCTED: the cell the stand walk steps onto at 5806682 is latched as a refused
        warning (_warning_refused_cells) before that decision; the boards are the recorded ones."""
        turn = LIVE_STAND_WALK[0]
        y, x = self.rows[turn][1]
        dy, dx = {"7": (-1, -1), "8": (-1, 0), "9": (-1, 1), "4": (0, -1), "6": (0, 1),
                  "1": (1, -1), "2": (1, 0), "3": (1, 1)}[self.rows[turn][2]]
        warned = Position(y + dy, x + dx)

        def latch(policy, board):
            self.prepare(policy, board)
            if board.turn == turn:
                policy._warning_refused_cells.add(warned)

        until = [raw for raw in finale_416.boards(FIXTURE) if raw["turn"] <= turn]
        row = finale_416.drive(until, self.monrace, prepare=latch)[-1]
        self.assertEqual((row[0], row[3]), (turn, battle.STAND_WALK_REASON), row)
        self.assertNotEqual(row[2], self.rows[turn][2], row)


if __name__ == "__main__":
    unittest.main()
