"""n1-e life-011 (Angband 95F), 2026-12-14 02:39: working through loot piles stopped as a loop.

After a powered *Destruction* the character killed a stream of dragons on (58,122) (melee and the
absorbed devices, exempt from the driver's cell window), and from turn 7785450 worked through four
piles of 6 to 7 objects on (56,120) (57,121) (57,122) (58,122): pick-ups ('g...'), identification
by the absorbed power ('mAf<letter>', identify:dungeon-equipment / identify:pack-pressure),
autodestroy steps and junk destruction, one-cell seek-loot steps between the piles.  Every board
named a newly picked, identified or destroyed object; the window (40 decisions on at most 6 cells,
cli ``_is_looping``) filled with them and stopped the bot on turn 7785548: loop-detected.

Pinned (loot_progress ``advanced``, cli ``_cell_window_entry``):
- The recorded run is not stopped; without the hold (the boards counted as before) it stops on the
  live stop board.
- DECLARED CONSTRUCTED: loot steps that change nothing (the recorded failed cast's board, a pick-up
  with a full pack that takes nothing) are still counted and stopped.
- DECLARED CONSTRUCTED: a pick-up/drop cycle of one unidentified object on a recorded pile, which
  never lowers (objects here + unidentified pack entries), is still stopped.

Recorded (tests/extract_n1e_loot_pile_loop_1214_fixture.py): every decision from the last melee
before the loot (turn 7785420) to the stop, with the board the bot decided on.
"""
import tests  # noqa: F401 -- isolate live runtime files

import json
import lzma
import unittest
from collections import deque
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import cli, loot_progress
from hengbot.loop_detection import LOOP_WINDOW
from hengbot.model import InventoryItem, Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-loot-pile-loop-1214"
LAST_EXEMPT, STOP = 7785447, 7785548
FAILED_CAST_TURN = 7785528
FULL_PACK_PILE_TURN = 7785536
PILE_CELL = Position(58, 122)
FAILED_CAST = "呪文をうまく唱えられなかった！"
PACK_FULL = "もうザックには床にあるどのアイテムも入らない。"


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class _CellWindow:
    """The driver's cell window as cli's dungeon loop feeds it (``_cell_window_entry``)."""

    def __init__(self):
        self.recent = deque(maxlen=cli.MULTIPLIER_COMBAT_LOOP_WINDOW)
        self.previous = None
        self.entries = []
        self.stopped = None

    def feed(self, board, reason, key):
        entry = cli._cell_window_entry(board, reason, self.previous, key, None)
        self.previous = board
        self.entries.append((board.turn, entry))
        if entry == cli.CELL_WINDOW_HOLD:
            return
        if entry == cli.CELL_WINDOW_CLEAR:
            self.recent.clear()
            return
        self.recent.append((board.floor_key, board.player.position.y, board.player.position.x))
        if self.stopped is None and cli._is_looping(self.recent, window=LOOP_WINDOW):
            self.stopped = (len(self.entries), board.turn)


class LootPileLoop1214Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = {}
        for line in _xz("boards.jsonl.xz").splitlines():
            if line.strip():
                board = parse_snapshot(json.loads(line), monrace)
                cls.boards[board.turn] = board
        cls.decisions = [(turn, reason, key) for turn, reason, key in json.loads(_xz("decisions.json.xz"))
                         if reason != "loop-detected"]

    def _replay(self):
        window = _CellWindow()
        for turn, reason, key in self.decisions:
            window.feed(self.boards[turn], reason, key)
        return window

    def test_recorded_loot_piles_are_not_stopped(self):
        window = self._replay()
        self.assertIsNone(window.stopped)
        entries = dict(window.entries)
        self.assertEqual(entries[LAST_EXEMPT], cli.CELL_WINDOW_CLEAR)
        loot = [entry for turn, entry in window.entries if turn > LAST_EXEMPT]
        self.assertEqual(len(loot), LOOP_WINDOW)  # the live run counted all 40 and stopped
        self.assertNotIn(cli.CELL_WINDOW_CLEAR, loot)  # nothing after the fight empties the window
        self.assertGreater(loot.count(cli.CELL_WINDOW_HOLD), loot.count(cli.CELL_WINDOW_COUNT))
        # The failed cast advanced nothing and is counted.
        self.assertEqual(entries[FAILED_CAST_TURN], cli.CELL_WINDOW_COUNT)
        self.assertIn(FAILED_CAST, self.boards[FAILED_CAST_TURN].messages)

    def test_recorded_loot_piles_stop_without_the_hold(self):
        with mock.patch.object(cli.loot_progress, "advanced", return_value=False):
            window = self._replay()
        self.assertEqual(window.stopped and window.stopped[1], STOP)

    def test_loot_steps_that_change_nothing_still_stop(self):
        # DECLARED CONSTRUCTED: the recorded failed cast's board and the recorded full-pack pile
        # board, each repeated unchanged under the live reasons, as a cast that keeps failing
        # and a pick-up that keeps taking nothing.
        for turn, reason, key, message in (
                (FAILED_CAST_TURN, "identify:dungeon-equipment", "mAft", FAILED_CAST),
                (FULL_PACK_PILE_TURN, "pickup", "gaaaaaaa", PACK_FULL)):
            with self.subTest(turn=turn):
                board = replace(self.boards[turn], messages=(message,))
                window = _CellWindow()
                for _ in range(LOOP_WINDOW + 1):
                    window.feed(board, reason, key)
                self.assertEqual(window.stopped and window.stopped[0], LOOP_WINDOW)

    def test_pick_up_drop_cycle_of_one_object_still_stops(self):
        # DECLARED CONSTRUCTED: the recorded pile on (58,122) at the stop, and the same board with
        # one of its objects picked up into the pack unidentified; the two alternate (pick-up,
        # drop) so (objects here + unidentified pack entries) never falls.
        pile = self.boards[STOP]
        self.assertEqual(pile.player.position, PILE_CELL)
        grid = pile.grid_at(PILE_CELL)
        picked = InventoryItem(slot="v", name="大鎌 (5d3)", count=1, tval=22, sval=1,
                               aware=True, known=False, is_equipment=False)
        carried = replace(pile, grids={**pile.grids, PILE_CELL: replace(
            grid, object_count=grid.object_count - 1)}, inventory=[*pile.inventory, picked])

        def measure(board):
            return board.grid_at(PILE_CELL).object_count + sum(not item.known for item in board.inventory)
        self.assertEqual(measure(pile), measure(carried))
        window = _CellWindow()
        boards = [(carried, "pickup", "g"), (pile, "drop-item", "dv")] * LOOP_WINDOW * 2
        for board, reason, key in boards:
            window.feed(board, reason, key)
            if window.stopped:
                break
        self.assertIsNotNone(window.stopped)
        # Each pick-up advances (held), each drop gives the stages back (counted).
        self.assertLessEqual(window.stopped[0], 2 * LOOP_WINDOW)
        self.assertLess(loot_progress.remaining(carried), loot_progress.remaining(pile))


if __name__ == "__main__":
    unittest.main()
