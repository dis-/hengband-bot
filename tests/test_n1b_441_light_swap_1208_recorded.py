"""n1-b life-441 swapped its light 19 times in town and was discarded (2026-12-08 20:41).

n1-b life-441 (Mindflayer Magic-Eater CL9, bot-306729239) came up from the fundraising floor
(``fundraise:ascend`` turn 631950) with the 真鍮のランタン worn (5112 turns, five flasks of oil) and the
ego 不朽の眼の松明 {r盲;視明, @v0=g} in the pack (89 turns, the Q34 throwing torch, no other torch).
Decisions 159-177 were all the town's ``wield-light`` rung (ladder_objectives, policy
``_light_to_wield``), 'wl' each time (the pack letter 'l' names whichever light was off):

* worn lantern (boards 631951, 631967, ...): the visit target (equipment_target
  ``compared_target_piece``) had compared both lights and chose the torch for its resist blindness
  and see invisible -- the search never weighs fuel -- so the torch went on;
* worn torch (631959, 631976, ...): the worn light at or under TORCH_REFILL_FUEL with no spare
  torch (``low_without_refill``) skips the target and the rank and wears the lantern.

The predicate that differed between the two boards: the fuel test was asked of the worn light
only.  Three stops town:blocked:stage-deadline:equipment discarded the character.

Fix (one fuel question, lamp_fuel ``spent_without_refill``, asked of both lights): a spent
candidate never displaces a worn light that is not spent (both spent: the one with more fuel
stays), ahead of the target and the rank; and the town search's operational catalogue
(policy_equipment ``_operational_equipment_catalog``) leaves a spent carried light out while a
carried light that is not spent can take the slot, so no target wears it either.

Recorded: tests/fixtures/n1b-441-light-swap-1208.json.xz (tests/extract_n1b_441_light_swap_1208_
fixture.py).  The capture has no town-arrival checkpoint: a fresh policy decides the arrival board
through ``choose_key`` (the recorded ``~f``) and takes the recorded skill list.  It cannot reach
the town's ``wield-light`` rung through ``choose_key``: without the checkpoint it first asks for
the Home list (``home:request-knowledge-scan``, the capture holds no Home page), the character
screen calibration and the Q1 opening route, all answered before this capture.  The recorded
boards are therefore put to the rule the rung calls (``_light_to_wield``) and its key
(``_equipment_wield``, 'wl' as recorded), in their recorded order.

DECLARED CONSTRUCTED: the held visit target.  It is not in the incident's policy-state.json and
the search that decided it needs the Home pages and the character screen the capture lacks.  It is
built as the recorded wear shows it (the only path from the worn-lantern board to the torch): the
worn loadout with the torch as its light, decided on the carried catalogue (both lights compared).

Revert (each checked): without the candidate's fuel question in ``_light_to_wield``,
``test_the_worn_lantern_stays`` and the property test fail (the lantern board wears the torch, as
recorded); without the catalogue's exclusion, ``test_the_search_does_not_see_the_spent_torch``
fails.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import itertools
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import hengbot.policy  # noqa: F401 -- import order (circular import when run alone)
from hengbot import equipment_target
from hengbot.equipment_optimizer import Loadout, current_loadout
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import LANTERN_REFILL_FUEL, TORCH_REFILL_FUEL
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-441-light-swap-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
LANTERN = "真鍮のランタン"
TORCH = "不朽の眼の松明"
ARRIVAL, SKILLS, WORN_LANTERN, WORN_TORCH, WORN_LANTERN_AGAIN = 122, 125, 126, 127, 128


def _quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return call(*args)


def _raw(row):
    return copy.deepcopy(DATA["boards"][str(row)])


def _board(raw):
    return parse_snapshot(raw, MONRACE)


def _worn_light(board):
    return next(item for item in board.equipment if item.is_light)


def _fresh_policy(cleanup):
    holder = TemporaryDirectory()
    cleanup(holder.cleanup)
    policy = _policy(Path(holder.name), MONRACE)
    arrival = _board(_raw(ARRIVAL))
    policy.prime(arrival)
    key = _quiet(policy.choose_key, arrival)
    assert key == "~f\x1b", key
    policy.confirm_key_posted(key)
    policy.consume_skill_knowledge(_raw(SKILLS))
    return policy


def _swap(raw):
    """The board after 'wl': the pack light worn, the worn one in its pack letter."""
    raw = copy.deepcopy(raw)
    worn = next(item for item in raw["equipment"] if item["tval"] == 39)
    carried = next(item for item in raw["inventory"] if item["tval"] == 39)
    worn["slot"], carried["slot"] = carried["slot"], "light"
    raw["equipment"] = [carried if item is worn else item for item in raw["equipment"]]
    raw["inventory"] = [worn if item is carried else item for item in raw["inventory"]]
    return raw


class RecordingTest(unittest.TestCase):
    def test_the_recorded_swaps(self):
        decisions = DATA["decisions"]
        self.assertEqual(decisions[0][2:], ["<", "fundraise:ascend"])
        swaps = [row for row in decisions if row[3] == "wield-light"]
        self.assertEqual(len(swaps), 19)
        self.assertTrue(all(row[2] == "wl" for row in swaps))
        self.assertEqual(decisions[-1][3], "town:blocked:stage-deadline:equipment")
        lantern, torch = _board(_raw(WORN_LANTERN)), _board(_raw(WORN_TORCH))
        self.assertTrue(_worn_light(lantern).name.startswith(LANTERN))
        self.assertGreater(_worn_light(lantern).fuel, LANTERN_REFILL_FUEL)
        self.assertTrue(_worn_light(torch).name.startswith(TORCH))
        self.assertLessEqual(_worn_light(torch).fuel, TORCH_REFILL_FUEL)
        self.assertEqual([item.count for item in torch.inventory if item.is_oil], [5])
        self.assertEqual([item.name for item in torch.inventory if item.is_torch], [])


class FixedDriveTest(unittest.TestCase):
    """The recorded boards in their order: worn lantern, worn torch, worn lantern again."""

    def setUp(self):
        self.policy = _fresh_policy(self.addCleanup)
        _hold_target(self.policy, _board(_raw(WORN_LANTERN)), TORCH)

    def test_the_target_answers_the_torch(self):
        """The held target is the one the recorded wear followed (its light is the torch)."""
        board = _board(_raw(WORN_LANTERN))
        torch = next(item for item in board.inventory if item.is_torch)
        answer = equipment_target.compared_target_piece(
            self.policy, "light", torch, _worn_light(board))
        self.assertTrue(answer.name.startswith(TORCH), answer.name)

    def test_the_worn_lantern_stays(self):
        """631951 and 631967: bot-306729239 wore the spent torch here ('wl' wield-light)."""
        for row in (WORN_LANTERN, WORN_LANTERN_AGAIN):
            self.assertIsNone(self.policy._light_to_wield(_board(_raw(row))), row)

    def test_a_worn_spent_torch_gives_way_to_the_lantern_once(self):
        """631959: the torch worn, the lantern goes on ('wl', as recorded); the next board keeps it."""
        board = _board(_raw(WORN_TORCH))
        chosen = self.policy._light_to_wield(board)
        self.assertTrue(chosen.name.startswith(LANTERN), chosen)
        key = _quiet(self.policy._equipment_wield, board, "light-loadout", chosen, "light")
        self.assertEqual(key, "wl")
        after = _board(_raw(WORN_LANTERN_AGAIN))
        self.assertTrue(_worn_light(after).name.startswith(LANTERN))
        self.assertIsNone(self.policy._light_to_wield(after))

    def test_the_search_does_not_see_the_spent_torch(self):
        for row in (WORN_LANTERN, WORN_TORCH):
            board = _board(_raw(row))
            self.policy._refresh_carried_equipment_catalog(board)
            names = [owned.item.name for owned in self.policy._operational_equipment_catalog(board)
                     if owned.item.is_light and owned.origin in {"pack", "equipped"}]
            self.assertTrue(any(name.startswith(LANTERN) for name in names), (row, names))
            self.assertFalse(any(name.startswith(TORCH) for name in names), (row, names))


class LightPairFixedPointTest(unittest.TestCase):
    """For any pair of carried lights the light rule reaches a fixed point within one swap.

    The recorded worn-lantern board with the two lights' fuel, the oil and a spare torch varied,
    a held target choosing either light or none: if ``_light_to_wield`` wears the pack light, the
    board after that swap answers None.
    """

    FUELS = {"lantern": (0, 300, 1000, 1001, 5112), "torch": (0, 89, 500, 501, 2500)}

    def test_one_swap_at_most(self):
        policy = _fresh_policy(self.addCleanup)
        base = _raw(WORN_LANTERN)
        failures = []
        for lantern_fuel, torch_fuel, oil, spare, target in itertools.product(
                self.FUELS["lantern"], self.FUELS["torch"], (0, 5), (False, True),
                ("torch", "lantern", None)):
            raw = copy.deepcopy(base)
            lantern = next(item for item in raw["equipment"] if item["tval"] == 39)
            torch = next(item for item in raw["inventory"] if item["tval"] == 39)
            lantern["light_turns"], torch["light_turns"] = lantern_fuel, torch_fuel
            flask = next(item for item in raw["inventory"] if item["tval"] == 77)
            if oil:
                flask["count"] = oil
            else:
                raw["inventory"].remove(flask)
            if spare:
                extra = copy.deepcopy(torch)
                extra.update(slot="z", light_turns=2500, name="松明(2500ターンの寿命)",
                             inscription="", is_ego=False, known_flags=[])
                extra.pop("ego_id", None)
                raw["inventory"].append(extra)
            for start in (raw, _swap(raw)):
                board = _board(copy.deepcopy(start))
                setattr(policy, equipment_target.VISIT_TARGET_STATE, None)
                if target is not None:
                    _hold_target(policy, board, LANTERN if target == "lantern" else TORCH)
                chosen = policy._light_to_wield(board)
                if chosen is None or not (chosen.name.startswith(LANTERN)
                                          or chosen.name.startswith(TORCH)):
                    continue
                after = _board(_swap(start))
                if target is not None:
                    _hold_target(policy, after, LANTERN if target == "lantern" else TORCH)
                again = policy._light_to_wield(after)
                if again is not None and (again.name.startswith(LANTERN)
                                          or again.name.startswith(TORCH)):
                    failures.append((lantern_fuel, torch_fuel, oil, spare, target,
                                     _worn_light(board).name, chosen.name, again.name))
        self.assertEqual(failures, [])


def _hold_target(policy, board, light):
    """DECLARED CONSTRUCTED (module docstring): a held target whose light is ``light``."""
    policy._refresh_carried_equipment_catalog(board)
    catalogue = tuple(policy._equipment_catalog.items)
    piece = next(owned for owned in catalogue
                 if owned.item.is_light and owned.item.name.startswith(light))
    worn = current_loadout(catalogue)
    slots = dict(worn.slots)
    slots["light"] = piece
    candidates, pieces = policy._visit_candidate_census(catalogue)
    result = type("Result", (), {"best": type("Best", (), {
        "loadout": Loadout(tuple(sorted(slots.items())), worn.hand_mode)})()})()
    setattr(policy, equipment_target.VISIT_TARGET_STATE, equipment_target.VisitTarget(
        policy._town_visit_epoch, candidates, (False, None, None, 0, (False, False)), result,
        pieces))


if __name__ == "__main__":
    unittest.main()
