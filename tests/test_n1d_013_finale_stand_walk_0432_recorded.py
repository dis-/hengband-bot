"""n1-d life-013's finale stop on Angband 99F at 2026-12-19 04:32 (coordinator, loop-detected).

n1-d life-013 (Zombie Magic-Eater CL50, build bot-462fde390) fought Oberon on 99F, Oberon shown
by telepathy at (14,55).  The decision rows: at (22,60) the stand walk '9' toward the stand
(14,60); at (21,61) the stand given up with 'around-melt-dud' and the approach '1' back to (22,60)
(or the hold '5'), every board from 5817943 to 5818063.

The way around (``_around_way``) to (14,60) went through (20,61), a cell an earlier melt left
unchanged (``Battle.dud_melts``); from (22,60) its first move was the step to (21,61), from (21,61)
the melt of the dud, which the mover (``_around_move``) refuses.  The planner and the mover now
read one answer (``_around_entry``).

Recorded: the capture's snapshot ring (C:/hengband-backups/state-logs/
n1d-013-99f-stand-walk-loop-20261218/capture-0432.tgz, state.jsonl.gz), 54 boards, with the
decision rows (bot-decisions.jsonl.gz) as each board's ``_live``, replayed open-loop
(tests/support/finale_416).  The battle the 04:32 process restored is the fixture's first row:
the quest-plan record (extra-2124.tgz quest-plan.pkl, ``_angband_finale_battle`` at turn 5817943,
the first board of this run; no melt was made between) decoded with a restricted unpickler.  Its
twelve dud cells include (20,61), the cell the rows' 'around-melt-dud' names.

DECLARED (the harness): the Magic-Eater lists are tests/support/finale_416's, with the Stone to
Mud power at 12 uses -- the capture's policy-state is the 11:26 checkpoint and has no lists; every
board checks sealed_pocket.melt_charges equals the row's ``melt_charges`` (12).
"""
import tests  # noqa: F401 -- isolate live runtime files

import gzip
import json
import unittest

from hengbot import angband_finale_battle, sealed_pocket
from hengbot.model import Position
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-stand-walk-n1d-013-0432.jsonl.gz"
DUD = (20, 61)        # the way's first cell from (21,61): 'around-melt-dud' on the rows
STEP_CELL = (21, 61)  # where live gave the stand up
STAND = (14, 60)
STONE_TO_MUD = 12     # the rows' melt_charges


def _rows():
    with gzip.open(finale_416.FIXTURES / FIXTURE, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _restore(held, state) -> None:
    """The battle the 04:32 process restored (the fixture's first row)."""
    stand = state["stand"]
    held.phase = state["phase"]
    held.last_seen = tuple(state["last_seen"])
    held.prev_hp = state["prev_hp"]
    held.prior_monsters = frozenset(state["prior_monsters"])
    held.stand = angband_finale_battle.Stand(tuple(stand["cell"]), tuple(stand["aim"]),
                                             tuple(stand["step"]), stand["distance"],
                                             stand["held"])
    held.restoration_read = state["restoration_read"]
    turn, cell, why = state["dropped"]
    held.dropped = (turn, tuple(cell), why)
    held.trail_goal = tuple(state["trail_goal"])
    held.trail = {tuple(cell) for cell in state["trail"]}
    held.shun_held = state["shun_held"]
    held.surveys = tuple(tuple(entry) for entry in state["surveys"])
    held.dud_melts = {Position(*cell) for cell in state["dud_melts"]}


class N1d013StandWalk0432RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = _rows()
        cls.state = rows[0]
        boards = [row for row in rows if row.get("type") == "player_turn"]
        cls.live = {row["turn"]: row["_live"] for row in boards}
        cls.charges, cls.given_up, restored = {}, {}, []

        def prepare(policy, board):
            held = angband_finale_battle.battle(policy, board)
            if not restored:
                _restore(held, cls.state)
                restored.append(board.turn)
            cls.charges[board.turn] = sealed_pocket.melt_charges(policy, board)

        lists = finale_416.LISTS
        finale_416.LISTS = {**lists, "wand": ((6, STONE_TO_MUD), (29, 30))}
        try:
            monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
            cls.decided = finale_416.drive(boards, monrace, prepare=_recording(prepare, cls))
        finally:
            finale_416.LISTS = lists

    def test_the_restored_state_is_live(self):
        """The dud the rows name is in the restored battle, and every board's Stone to Mud uses
        equal the row's."""
        self.assertIn(list(DUD), self.state["dud_melts"])
        self.assertEqual(self.state["stand"]["cell"], list(STAND))
        for turn, charges in self.charges.items():
            shown = {entry["melt_charges"] for entry in self.live[turn]} - {None}
            self.assertTrue(shown <= {charges}, (turn, shown, charges))

    def test_no_stand_is_given_up_on_the_dud(self):
        """The way around is planned only through cells its mover takes: live gave (14,60) up on
        every board at (21,61) with 'around-melt-dud'."""
        refused = [(turn, why) for turn, why in self.given_up.items() if why == "around-melt-dud"]
        self.assertEqual(refused, [])

    def test_at_the_step_cell_the_way_goes_on(self):
        """At (21,61) the battle answers the way around (a melt off the duds, or a step), never
        the approach back to (22,60) that live took."""
        at = [row for row in self.decided if row[1] == STEP_CELL
              and not (row[3] or "").startswith("angband-finale:haste")]
        self.assertTrue(at)
        for row in at:
            self.assertTrue((row[3] or "").startswith((angband_finale_battle.STAND_WALK_REASON,
                                                       angband_finale_battle.MELT_REASON)), row)
            self.assertNotEqual(row[2], "1", row)


def _recording(prepare, cls):
    """``prepare``, and after each decision the reason the stand was given up on that board."""
    last = {}

    def wrapped(policy, board):
        held = getattr(policy, angband_finale_battle.MEMORY, None)
        if held is not None and last:
            given = getattr(held, "stand_given_up", None)
            if given is not None and given[0] == last["turn"]:
                cls.given_up[last["turn"]] = given[2]
        prepare(policy, board)
        last["turn"] = board.turn

    return wrapped


if __name__ == "__main__":
    unittest.main()
