"""n1-a life-547 (Amberite Chaos Warrior Lv2, HP 67) in town, 2026-12-14 19:48: the retreat
from a sleeping town monster stepped back onto the Alchemist's entrance, and the store
receipt of a property read.

Recorded (tests/extract_n1a_547_town_1214_fixture.py, ``n1a-547-town-1214``): after the
Alchemist purchase the character stood on the entrance (37,91) with a sleeping 戦傷兵士 (race
18) at (34,91).  The town end stepped off the entrance (town:entrance-step-off:town:end-step-off),
the material-engagement retreat (``threat:avoid-engagement``, policy_combat ``_flee_step``)
stepped back onto the entrance cell -- the farthest cell from the sleeper -- which entered the
Alchemist, and the store visit left at once (shop:observe-and-leave).  Three rounds later every
exit of the entrance was a retreat's vetoed cell and the step-off posted nothing
(town:entrance-wait-refused:livelock:exhausted, the no-key-exhausted stop).

Fix: in town the retreat never steps onto a store or building cell (a step there opens its page,
no retreat).  The retreat steps to another cell away from the sleeper.

The store-entry replan's receipt (live: town:blocked:work-contract:unmapped-producer naming
town_arbiter ``_store_entry_wait_key``): the replan composed the same native travel key the visit
had stored, and the observer read the property getter's return of it as an unknown returning
child.  A property getter is no producer (town_work ``_property_getter``).

DECLARED CONSTRUCTED: a fresh production policy primed with each retreat board asks the retreat
(policy_combat ``_flee_step``) against the board's visible monsters: a fresh policy does not
rebuild the visit (it decides the town's other work there), so the rung that asked the retreat
live is not replayed.  The property case is a minimal class.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_work
from hengbot.model import Position, parse_snapshot
from hengbot.policy_constants import DIRECTION_DELTAS
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1a-547-town-1214"
ENTRANCE = (37, 91)
AVOID = "threat:avoid-engagement"
VETERAN = 18
# The boards the live retreat stepped onto the entrance from: (36,90), (36,91), (36,92).
RETREAT_BOARDS = (1, 4, 7)


def _step(position, key):
    dy, dx = DIRECTION_DELTAS[key]
    return Position(position.y + dy, position.x + dx)


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


class N1a547EntranceRetreatTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = _xz("boards.json.xz")
        cls.live = _xz("live-decisions.json.xz")

    def retreat(self, index):
        """(board, the retreat's step) on board ``index`` (a fresh policy primed with it)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        board = parse_snapshot(copy.deepcopy(self.boards[index]), self.monrace)
        with contextlib.redirect_stdout(io.StringIO()):
            policy.prime(board)
            step = policy._flee_step(board, list(board.visible_monsters))
        return board, step

    def test_the_record(self):
        reasons = [reason for _turn, reason, _key in self.live]
        self.assertEqual(reasons.count(AVOID), 3)
        self.assertEqual(self.live[-1][1], "town:entrance-wait-refused:livelock:exhausted")
        # The live retreats, each from a step-off cell back onto the entrance (37,91).
        for index in RETREAT_BOARDS:
            board = parse_snapshot(copy.deepcopy(self.boards[index]), self.monrace)
            turn, reason, key = self.live[index]
            with self.subTest(turn=turn):
                self.assertEqual((turn, reason), (board.turn, AVOID))
                target = _step(board.player.position, key)
                self.assertEqual((target.y, target.x), ENTRANCE)
                self.assertGreaterEqual(board.grid_at(target).store_number, 0)

    def test_the_retreat_never_steps_onto_the_entrance(self):
        # The entrance was the only neighbour farther from the sleeper (the Alchemist's walls
        # beside it): with it refused no retreat step is left, _avoid_engagement_key answers
        # None and the ladder's later rungs decide, as for any board without a retreat.
        for index in RETREAT_BOARDS:
            board, step = self.retreat(index)
            with self.subTest(turn=board.turn, step=step):
                sleeper = next(monster for monster in board.visible_monsters
                               if monster.race_id == VETERAN)
                self.assertTrue(sleeper.asleep)
                self.assertTrue(step is None or board.grid_at(step).store_number < 0, step)
                self.assertTrue(step is None or (step.y, step.x) != ENTRANCE, step)


class _Holder:
    def __init__(self, key):
        self._stored = key

    @property
    def stored_key(self):
        return self._stored


class PropertyGetterTest(unittest.TestCase):
    def test_a_property_getter_is_no_returning_producer(self):
        holder = _Holder("\x1b`n%.")
        code = _Holder.stored_key.fget.__code__
        frame = type("Frame", (), {"f_globals": {"_Holder": _Holder}})()
        self.assertTrue(town_work._property_getter(code, frame))
        self.assertFalse(town_work._property_getter(_Holder.__init__.__code__, frame))
        self.assertEqual(holder.stored_key, "\x1b`n%.")


if __name__ == "__main__":
    unittest.main()
