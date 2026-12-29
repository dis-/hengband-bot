"""town-slow-1229: the town's equipment search and its quest force ask each figure once.

n1-b life-476 (2026-12-29 07:04-07:16, build bot-c38834aa3, BOT-SLOW): town keys of 10-29 s, the
inline exact search of a catalogue just under its 44-item limit, 14,336 to 55,296 sets as weapons
and shields were picked up.  Half of it was the gear stages (every partial set's reading made again
from all its pieces, its key made for every comparison of the sort, dominance compared axis by
axis), half the evaluator (every blow's damage again for each armour class and flag set).

Fixture (extract_n1b_476_gear_states_1229_fixture): the catalogue of that life and what the build
before the repair answered at each gear stage.  The counts are of calls, so no clock is read.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from extract_n1b_476_gear_states_1229_fixture import digest
from hengbot import quest_force_rows, warrior_defense_evaluator, warrior_loadout_search
from hengbot.equipment_optimizer import (
    RING_SLOTS, Loadout, OwnedEquipment, loadout_light_radius,
)
from hengbot.model import InventoryItem, flag_light_radius
from hengbot.monster_ranged_evaluator import evaluate_warrior_ranged_defense
from hengbot.policy import HengbotPolicy
from hengbot.warrior_defense_evaluator import evaluate_warrior_defense
from hengbot.warrior_loadout_evaluator import loadout_defense_inputs, loadout_max_hp
from hengbot.warrior_optimization import WarriorEvaluatorCache, prepare_warrior_optimization
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_background_loadout_search_1220 import RecordedBoard

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-476-gear-states-1229.json.gz"
RETENTION = Path(__file__).with_name("fixtures") / "n1c-255-retention-1229"


def _recorded():
    row = json.loads(gzip.decompress(FIXTURE.read_bytes()).decode("utf-8"))
    items = {}
    for each in row["items"]:
        item = dict(each["item"])
        item["known_flags"] = frozenset(item["known_flags"])
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: nothing changed, the recorded pieces read back from JSON
        items[each["id"]] = OwnedEquipment(**{**each, "item": InventoryItem(**item)})
    return items, row["calls"]


def _stages(items, call):
    return warrior_loadout_search._gear_states(
        tuple(items[each] for each in call["legal"]),
        hand_mode=call["hand_mode"],
        current_by_slot=call["current_by_slot"],
        current_item_ids=frozenset(call["current_item_ids"]),
        pinned={slot: items[each] for slot, each in call["pinned"].items()},
        require_light=call["require_light"],
        required_flags=frozenset(call["required_flags"]),
        mana_class_id=call["mana_class_id"])


class GearStages1229Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items, cls.calls = _recorded()

    def test_the_recorded_states_in_their_order_each_piece_read_once(self):
        """Before: one reading for every partial set of every stage (tens of thousands)."""
        self.assertTrue(any(call["truncated"] for call in self.calls))
        for call in self.calls:
            with self.subTest(hand_mode=call["hand_mode"]):
                reading = mock.Mock(side_effect=warrior_loadout_search._gear_state)
                with mock.patch.object(warrior_loadout_search, "_gear_state", reading):
                    states, truncated = _stages(self.items, call)
                self.assertEqual((len(states), truncated, digest(states)),
                                 (call["states"], call["truncated"], call["digest"]))
                # The empty set, and each piece alone (a ring at both ring slots).
                rings = sum(self.items[each].item.tval == 45 for each in call["legal"])
                self.assertLessEqual(reading.call_count, 1 + len(call["legal"]) + rings)

    def test_a_loadouts_sums_are_those_of_its_pieces(self):
        states, _ = _stages(self.items, self.calls[0])
        for state in states[::50]:
            pieces = [item for _, item in state.slots]
            flags = frozenset().union(*(item.flags for item in pieces))
            self.assertEqual(state.flags, flags)
            self.assertEqual(state.non_ring_flags, frozenset().union(
                *(item.flags for slot, item in state.slots if slot not in RING_SLOTS)))
            self.assertEqual(state.item_ids, {item.id for item in pieces})
            for flag in flags | {0}:
                self.assertEqual(state.pval_total(flag), sum(
                    item.item.pval for item in pieces if flag in item.flags))
            self.assertEqual(loadout_light_radius(state), sum(
                flag_light_radius(item.flags) for item in pieces))
            again = Loadout(state.slots[:-1], state.hand_mode)
            self.assertEqual(again.item_ids, {item.id for item in pieces[:-1]})


class EvaluatorTables1229Test(unittest.TestCase):
    """The recorded dual-wield board (test_background_loadout_search_1220), whose encounters are
    recorded too."""

    def test_a_kept_blow_and_selection_are_the_ones_made_new(self):
        cache = WarriorEvaluatorCache()
        damage = mock.Mock(side_effect=warrior_defense_evaluator.expected_blow_hp_damage)
        with mock.patch("hengbot.warrior_optimization.normal_encounters",
                        return_value=RecordedBoard.encounters), \
                mock.patch.object(warrior_defense_evaluator, "expected_blow_hp_damage", damage):
            preparation = prepare_warrior_optimization(
                RecordedBoard.snapshot, RecordedBoard.items, RecordedBoard.knowledge, depth=None,
                home_scan_complete=True, calibration=RecordedBoard.calibration,
                evaluator_cache=cache, timeout_seconds=600)
        evaluator, asked = cache.evaluator, damage.call_count
        blows = sum(len(target.knowledge.blows) for target in RecordedBoard.encounters)
        self.assertGreater(len(evaluator._defense), 20)
        # Before: every blow for every defense reading.
        self.assertLess(asked, blows * len(evaluator._defense) / 3)
        for found in (preparation.result.best, *preparation.result.top_candidates,
                      *preparation.result.pareto_frontier):
            kept = evaluator(found.loadout)
            inputs = loadout_defense_inputs(found.loadout, evaluator.inputs)
            self.assertEqual(kept.defense, evaluate_warrior_defense(
                found.loadout, inputs, evaluator.encounters))
            self.assertEqual(kept.ranged, evaluate_warrior_ranged_defense(
                found.loadout.flags | evaluator.inputs.defense.intrinsic_flags,
                saving_skill=inputs.saving_skill,
                player_hp=loadout_max_hp(found.loadout, evaluator.inputs),
                encounters=evaluator.encounters,
                selection_context=evaluator.inputs.spell_selection))


class QuestForceOnce1229Test(unittest.TestCase):
    """n1-c life-255's town arrival of 07:33 (4.1 s): the pack's retention asked the next quest's
    force again for every stack of every selector, as on its 07:28 visit's full-Home sales (11 s a
    decision, 110,000 times in 49 keys)."""

    def test_one_decision_measures_the_quest_rows_a_few_times(self):
        measured = mock.Mock(side_effect=quest_force_rows.resolve)
        asked = []
        force = HengbotPolicy._strategy_force_for_snapshot

        def counted(policy, snapshot, profile, **given):
            asked.append(profile.quest_id)
            return force(policy, snapshot, profile, **given)

        with (TemporaryDirectory() as raw,
              mock.patch.object(quest_force_rows, "resolve", measured),
              mock.patch.object(HengbotPolicy, "_strategy_force_for_snapshot", counted)):
            policy, _journal, steps = load(RETENTION, Path(raw), driver=cli_driver(Path(raw)))
            # The arrival's long Home history must not outlive this test (test_spare_gear_recorded).
            self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
            recorded, supply = next(iter(steps))
            board = supply()
            asked.clear()
            measured.reset_mock()
            with contextlib.redirect_stdout(io.StringIO()):
                chosen = policy.choose_key(board)
        self.assertEqual((chosen, policy.last_reason), (recorded["key"], recorded["reason"]))
        self.assertGreater(len(asked), 200)
        # Before: once each time it is asked.
        self.assertLess(measured.call_count, len(asked) / 4)


if __name__ == "__main__":
    unittest.main()
