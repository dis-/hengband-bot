"""n1-c life-251 (Magic-Eater), Angband 99F, 2026-12-27 20:11-20:22, stationary:exhausted:
angband-finale:hold: 796 boards of the hold.

Oberon, unhurt, was shown by telepathy on every board at (7,97) or (8,97) behind a vault's permanent
rock, the player at (8,78): 19 away, past the powered *Destruction*'s sure radius (18), no stand, no
wait cell and no walk nearer.  Only a hurt target's refused boards were bounded.  Coordinator
2026-12-27 (decision B): the unhurt one's are counted too (angband_finale_battle ``_hurt_hold_key``),
and at ``STALEMATE_BOARDS`` the battle's Teleportation answers (owner 2026-11-20
「テレポートで離脱して繰り返す」).

Fixtures finale-hold-n1c-251-1227 (the 90 boards of the stop's capture) and its ``-earlier`` (the
same floor's boards before them, for the remembered map): tests/extract_n1c_251_finale_hold_1227_fixture.py.
Open-loop, with tests/support/finale_416's DECLARED state.  DECLARED RECONSTRUCTED from the
capture's decision log: the battle past its arrival sweep (``phase`` "battle"), no way around with
Stone to Mud (``_around_way`` None: every board read ``stand`` null with ``no_stand`` "rays=5
refused=0 exposed=0 unreached=5", which ``_choose_stand`` writes only then) and no wait cell
(``_outflank_plan`` None: "outflank=no-cell").  What shut both is in no capture (the battle's dud
melts are not recorded): on the remembered map alone the replay finds a way and a wait cell."""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import unittest
from types import SimpleNamespace
from unittest import mock

from hengbot import angband_finale_battle, destruction_use
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-hold-n1c-251-1227.jsonl.gz"
EARLIER = "finale-hold-n1c-251-1227-earlier.jsonl.gz"
OBERON = 860  # MonraceDefinitions.jsonc
BOUND = angband_finale_battle.STALEMATE_BOARDS
HOLD = angband_finale_battle.HOLD_REASON
TELEPORT = angband_finale_battle.TELEPORT_REASON


def drive(boards):
    escapes = []
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    earlier = finale_416.boards(EARLIER)

    def prepare(policy, board):
        while earlier:  # the map of the floor the live process remembered
            policy._with_grid_memory(parse_snapshot(earlier.pop(0), monrace))
        held = angband_finale_battle.battle(policy, board)
        if held.phase == angband_finale_battle.SWEEP:
            held.phase = angband_finale_battle.BATTLE
        if held.escape is not None:
            escapes.append(held.escape)
    with mock.patch.multiple(angband_finale_battle, _around_way=lambda *_a, **_k: None,
                             _outflank_plan=lambda *_a, **_k: None):
        rows = finale_416.drive(boards, monrace, prepare=prepare)
    return rows, escapes


class UnhurtHold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boards = finale_416.boards(FIXTURE)
        cls.rows, cls.escapes = drive(copy.deepcopy(cls.boards))
        cls.first = next((n for n, row in enumerate(cls.rows)
                          if (row[3] or "").startswith(TELEPORT)), None)

    def test_the_record(self):
        self.assertEqual(len(self.boards), 90)
        for board in self.boards:
            shown = [monster for monster in board["detected_monsters"]
                     if monster["race_id"] == OBERON]
            self.assertEqual([(m["esp"], m["health"], m["x"]) for m in shown],
                             [(True, "unhurt", 97)])
            self.assertIn(shown[0]["y"], (7, 8))
            self.assertEqual((board["player"]["y"], board["player"]["x"]), (8, 78))

    def test_the_unhurt_stalemate_teleports_after_the_bound(self):
        """The stalemate's ``STALEMATE_BOARDS``-th held board is the first refused one; the teleport comes
        on the ``STALEMATE_BOARDS``-th refused board."""
        self.assertIsNotNone(self.first, self.rows[:40])
        held = [row for row in self.rows[:self.first] if row[3] == HOLD]
        self.assertEqual(len(held), 2 * BOUND - 2, self.rows[:self.first + 1])
        self.assertIn("stalemate-hold", self.escapes[0]["rules"])

class Refusals(unittest.TestCase):
    """The stalemate's other two answers beside the count, on constructed boards."""
    TARGET = SimpleNamespace(position=Position(7, 97), hp=30000, max_hp=30000)

    def ask(self, turn, held, *, sure, step=None):
        policy = SimpleNamespace(_step_toward=lambda _board, _step: "4", last_reason=None)
        board = SimpleNamespace(turn=turn, player=SimpleNamespace(position=Position(8, 78)))
        with mock.patch.object(destruction_use, "in_sure_radius", return_value=sure), \
                mock.patch.multiple(angband_finale_battle, _destroy=mock.Mock(return_value=None),
                                    _safe_step=mock.Mock(return_value=step),
                                    _teleport_away=mock.Mock(return_value="teleport")):
            return angband_finale_battle._stalemate_destruction_key(policy, board, held, self.TARGET)

    def test_a_refused_cast_is_bounded_too(self):
        held = angband_finale_battle.Battle()
        self.assertEqual([self.ask(turn, held, sure=True) for turn in range(BOUND)],
                         [None] * (BOUND - 1) + ["teleport"])

    def test_a_walk_starts_the_count_again(self):
        held = angband_finale_battle.Battle()
        self.ask(1, held, sure=False)
        self.assertIsNotNone(held.hurt_holds)
        self.assertEqual(self.ask(2, held, sure=False, step=Position(8, 79)), "4")
        self.assertIsNone(held.hurt_holds)


if __name__ == "__main__":
    unittest.main()
