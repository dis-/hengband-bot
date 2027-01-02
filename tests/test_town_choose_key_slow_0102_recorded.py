"""town-choose-key-slow-0102: the town's decisions compute each thing once, and choose the same keys.

n1-d life-035 (2027-01-02, BOT-SLOW): town keys of 5 to 6.5 s, one equipment search each, which read
every piece's figures again for every pair of a full Home and every set's again for every pair of
sets.  n1-a life-550: the map flooded four times for a goal no walk reaches.  Every bot: the
retention of each stack asked the next quest and the spell books anew.

Fixtures: the inputs of n1-d's first search of its recorded 10:30 town visit
(extract_n1d_035_search_0102_fixture), and the start of n1-a's town arrival of 10:56
(extract_n1a_550_town_0102_fixture).  The counts are of calls, so no clock is read.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import pickle
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (
    equipment_optimizer, goal_route, me_loadout_offense, realm_spell_book,
    warrior_equipment_evaluator, warrior_loadout_search,
)
from hengbot.policy import staged_prompt_chain_matches
from hengbot.speed_valuation import loadout_speed, time_device, time_melee, time_ranged
from hengbot.warrior_loadout_evaluator import CachedWarriorLoadoutEvaluator
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_background_loadout_search_1220 import RecordedBoard

FIXTURES = Path(__file__).with_name("fixtures")
SEARCH = pickle.loads(lzma.decompress((FIXTURES / "n1d-035-search-0102.pkl.xz").read_bytes()))
TOWN = FIXTURES / "n1a-550-town-0102"
# The arguments of ``_search_memory_key`` read here.
ITEMS, CURRENT, PINNED, EXCLUDED, INPUTS, FLAG_SETS, REPAIR, REQUIRE_LIGHT, STAFF_GATE = (
    0, 1, 2, 3, 5, 10, 11, 12, 17)


class SearchFigures0102Test(unittest.TestCase):
    def test_the_prune_reads_each_piece_twice_and_answers_as_pair_by_pair(self):
        class_id = SEARCH[INPUTS].combat.class_id
        items = tuple(item for item in SEARCH[ITEMS] if item.exploration_legal)
        protected = SEARCH[CURRENT].item_ids
        pairwise = tuple(
            item for item in items if item.id in protected or sum(
                other.id != item.id
                and warrior_loadout_search._catalog_dominates(other, item, class_id)
                for other in items) < warrior_loadout_search._slot_capacity(item))
        parts = mock.Mock(side_effect=warrior_loadout_search._item_dominance_parts)
        with mock.patch.object(warrior_loadout_search, "_item_dominance_parts", parts):
            pruned = warrior_loadout_search._prune_dominated_catalog(items, protected, class_id)
        self.assertEqual(pruned, pairwise)
        self.assertLess(len(pruned), len(items))
        # Before: twice for every pair of pieces.
        self.assertLessEqual(parts.call_count, 2 * len(items))

    def test_the_frontier_is_the_sets_no_other_beats(self):
        def figures(entry):
            metrics = entry.metrics
            return (time_melee(metrics), time_ranged(metrics), time_device(metrics),
                    metrics.survival_turns, metrics.combat_margin, loadout_speed(metrics),
                    metrics.secondary_value, metrics.utility_value)

        def beats(one, other):
            pairs = list(zip(figures(one), figures(other)))
            return (all(a >= b for a, b in pairs)
                    and one.metrics.relevant_traits >= other.metrics.relevant_traits
                    and (any(a > b for a, b in pairs)
                         or one.metrics.relevant_traits > other.metrics.relevant_traits))

        field = RecordedBoard.prepare(None, timeout_seconds=600).result.chosen_band_entries
        frontier = equipment_optimizer._pareto_frontier(field)
        self.assertGreater(len(field), len(frontier))
        self.assertEqual(
            [id(entry) for entry in frontier],
            [id(entry) for entry in field if not any(beats(other, entry) for other in field)])

    def test_the_devices_are_measured_once_for_what_they_read(self):
        """The Magic-Eater's figures of a pass's sets: the same as made new from all their flags."""
        inputs = SEARCH[INPUTS]
        self.assertIsNotNone(inputs.magic_eater)
        sets = list(warrior_loadout_search.enumerate_single_slot_variants(
            SEARCH[ITEMS], current_item_ids=SEARCH[CURRENT].item_ids,
            pinned=SEARCH[PINNED], excluded_item_ids=SEARCH[EXCLUDED],
            require_light=SEARCH[REQUIRE_LIGHT], required_flags=SEARCH[FLAG_SETS][-1],
            repair_flags=SEARCH[REPAIR], staff_gate=SEARCH[STAFF_GATE],
            mana_class_id=inputs.combat.class_id))[:150]
        evaluator = CachedWarriorLoadoutEvaluator(inputs, RecordedBoard.encounters)
        measured = mock.Mock(side_effect=me_loadout_offense.magic_eater_device_dps)
        with mock.patch("hengbot.warrior_loadout_evaluator.magic_eater_device_dps", measured):
            found = [evaluator(loadout).metrics.device_dps for loadout in sets]
        self.assertEqual(found, [me_loadout_offense.magic_eater_device_dps(
            inputs.magic_eater, loadout.pval_total(me_loadout_offense.TR_INT),
            loadout.flags | inputs.defense.intrinsic_flags, RecordedBoard.encounters)
            for loadout in sets])
        # Before: once for every set of flags.
        self.assertLess(measured.call_count, len({loadout.flags for loadout in sets}) / 2)

    def test_a_criticals_mean_is_summed_once_for_every_to_hit(self):
        evaluator = warrior_equipment_evaluator
        rolled = mock.Mock(side_effect=evaluator._critical_damage)
        evaluator._critical_mean.cache_clear()
        self.addCleanup(evaluator._critical_mean.cache_clear)
        with mock.patch.object(evaluator, "_critical_damage", rolled):
            found = [evaluator._critical_mean(150, 33, False) for _to_hit in range(5)]
        self.assertEqual(rolled.call_count, 650)
        self.assertEqual(found, [sum(
            evaluator._critical_damage(150 + roll, 33) for roll in range(1, 651)) / 650] * 5)


class TownBoards0102Test(unittest.TestCase):
    def test_the_recorded_keys_without_every_pass_for_a_goal_out_of_reach(self):
        nearest, passes, missed = goal_route.nearest_goal_path, [], []
        real_blocked = goal_route._blocked

        def counted(policy, snapshot, predicate, entrance_cells):
            passes.clear()
            found = nearest(policy, snapshot, predicate, entrance_cells)
            if found is None:
                missed.append(len(passes))
            return found

        def blocked(index, cells):
            passes.append(index)
            return real_blocked(index, cells)

        books = mock.Mock(side_effect=realm_spell_book.is_cast_book)
        chosen, recorded = [], []
        with (TemporaryDirectory() as raw,
              mock.patch.object(goal_route, "nearest_goal_path", counted),
              mock.patch.object(goal_route, "_blocked", blocked),
              mock.patch.object(realm_spell_book, "is_cast_book", books)):
            policy, _journal, steps = load(TOWN, Path(raw), driver=cli_driver(Path(raw)))
            self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
            driver = cli_driver(Path(raw))
            for row, supply in steps:
                with contextlib.redirect_stdout(io.StringIO()):
                    board = supply()
                    key = policy.choose_key(board)
                    chosen.append((key, policy.last_reason))
                    key = driver(policy, board, key)
                recorded.append((row["key"], row["reason"]))
                if key:
                    policy.confirm_key_posted(key)
                    chain = policy.peek_staged_prompt_chain()
                    if chain is not None and staged_prompt_chain_matches(chain, key):
                        policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        self.assertEqual(chosen, recorded)
        # The first pass (then ``reach``'s one flood).  Before: a flood for each of the 4 passes.
        self.assertEqual(set(missed), {1})
        # Before: some 70,000 a board, every Home piece asked for each book wanted.
        self.assertLess(books.call_count / len(chosen), 20000)


if __name__ == "__main__":
    unittest.main()
