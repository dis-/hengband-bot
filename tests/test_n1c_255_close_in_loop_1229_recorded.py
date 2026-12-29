"""The close-in's walk goes to a cell nearer than the nearest it has stood, so it never names the
cell it just left (n1-c life-255, Angband 100F, 2026-12-29 23:27, livelock-exhausted).

The record (life-255 jsonlog/bot-decisions.jsonl, turns 4759694-4759715, every row
``angband-finale:approach``, ``angband_finale.battle``: last_seen (12,81), shunned Jormungand at
(12,80)): the player on (10,70) '9', (9,71) '1', (10,70) '9', (9,71) '1', (10,70) '9', (9,71)
'7', (8,70) '3', (9,71) '7', (8,70) '3'.  game_distance to (12,81): (10,70) 12, (9,71) 11,
(8,70) 12.

DECLARED CONSTRUCTED: the three cells, the target's cell and the keys' order are the record's;
the boards are not replayed.  ``_route_step`` is replaced by one that answers as the record did
(the cell under the asked distance that is nearest by the recorded walk), so the test shows which
cells ``_close_in_key`` asks for, not that a walk to them exists on the recorded floor.
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest
from types import SimpleNamespace
from unittest import mock

from hengbot import angband_finale_battle as battle_module
from hengbot.model import Position, game_distance

SERPENT = Position(12, 81)
A, B, C = Position(10, 70), Position(9, 71), Position(8, 70)   # 12, 11 and 12 away
BEYOND = Position(10, 72)                                      # 10 away: the walk's real goal


class _Policy:
    last_reason = None

    def _step_toward(self, snapshot, cell):
        return cell


def _snapshot(here):
    cells = (A, B, C, BEYOND)
    grids = {cell: SimpleNamespace(known=True, passable=True, position=cell) for cell in cells}
    return SimpleNamespace(player=SimpleNamespace(position=here), grids=grids,
                           floor_key=(1, 100, 0))


def _recorded_walk(policy, snapshot, is_goal, *, avoid=frozenset()):
    """From (10,70) or (8,70) the only neighbour is (9,71); from (9,71) the walk to (10,72) runs
    through (10,70) (the direct cells are in the strong non-target's line of fire)."""
    here = snapshot.player.position
    if here in (A, C):
        return B if (is_goal(B) or is_goal(BEYOND)) else None
    return A if is_goal(BEYOND) else None


def _drive(starts):
    policy = _Policy()
    held = battle_module.Battle(floor=(1, 100, 0))
    setattr(policy, battle_module.MEMORY, held)
    target = SimpleNamespace(position=SERPENT)
    asked, steps = [], []

    def route(policy_, snapshot, is_goal, *, avoid=frozenset()):
        asked.append({cell for cell in snapshot.grids if is_goal(cell)})
        return _recorded_walk(policy_, snapshot, is_goal, avoid=avoid)
    with mock.patch.object(battle_module, "_route_step", route), \
            mock.patch.object(battle_module, "_line_key", lambda *a, **k: "LINE"):
        for here in starts:
            steps.append(battle_module._close_in_key(policy, _snapshot(here), target))
    return held, asked, steps


class N1c255CloseInLoop1229RecordedTest(unittest.TestCase):
    def test_the_record(self):
        self.assertEqual([game_distance(cell, SERPENT) for cell in (A, B, C, BEYOND)],
                         [12, 11, 12, 10])

    def test_back_on_the_farther_cell_the_left_cell_is_not_the_goal(self):
        # (10,70) -> (9,71) -> (10,70): on the second (10,70) board the goal is still a cell
        # under 11, so (9,71) is not asked for (reverted: asked == {B, BEYOND} there, the loop).
        held, asked, steps = _drive([A, B, A])
        self.assertEqual(asked[0], {B, BEYOND})
        self.assertEqual(asked[1], {BEYOND})
        self.assertEqual(asked[2], {BEYOND})
        self.assertEqual(held.close_best, 11)
        self.assertEqual(steps[:2], [B, A])

    def test_farther_than_the_nearest_with_no_walk_the_line_is_not_asked(self):
        # The greedy line steps "nearer than here": from (8,70) that is (9,71) again.
        with mock.patch.object(battle_module, "_route_step", lambda *a, **k: None), \
                mock.patch.object(battle_module, "_line_key", lambda *a, **k: "LINE"):
            policy = _Policy()
            held = battle_module.Battle(floor=(1, 100, 0))
            setattr(policy, battle_module.MEMORY, held)
            target = SimpleNamespace(position=SERPENT)
            self.assertEqual(battle_module._close_in_key(policy, _snapshot(B), target), "LINE")
            self.assertIsNone(battle_module._close_in_key(policy, _snapshot(C), target))

    def test_a_target_on_another_cell_or_an_escape_starts_anew(self):
        held = battle_module.Battle(floor=(1, 100, 0))
        self.assertEqual(battle_module._close_bound(held, SERPENT, 11), 11)
        self.assertEqual(battle_module._close_bound(held, SERPENT, 13), 11)
        self.assertEqual(battle_module._close_bound(held, Position(12, 82), 13), 13)
        battle_module._restart(held)
        self.assertEqual(battle_module._close_bound(held, Position(12, 82), 40), 40)


if __name__ == "__main__":
    unittest.main()
