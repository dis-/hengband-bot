"""town-finale-search-speed-1222: the loadout memory keys the board's maximum HP and the weapon
proficiency as the search reads them.

n1-d life-017 (Zombie Magic-Eater Lv50, finale preparation, 2026-12-22, build bot-ff14e8c26):
town decisions of 11-26 s, the finale's read-only search (policy_equipment
``_run_equipment_search``: the owned report and feasibility in the finale's rank) cut at
FINALE_SEARCH_SECONDS inline, so never remembered, and run again while the background worker's
complete answer waited under another key:

- 18:47 visit, row 3 (23.6 s): the town's finale key differed from the worker's (18:47:38) in
  ``inputs`` only, and only by ``current_hp`` 1038 against 1028 (a digest search over every input
  field).  ``current_hp`` is read by ``max_hp_with_con_bonus`` only without a calibrated base HP;
  the board's maximum HP carries a timed heroism's +10.
- 18:55 visit, rows 7 and 25 (13.3 s and 12.1 s of finale search): the two keys differed in
  ``items`` only, by the weapon proficiency 4574 -> 4575 of three Home polearms (a hit in town).
  The search reads it only as the melee to-hit term ((exp - 4000) / 200), the launcher's term and
  by comparison between the pieces.

The fixture holds the recorded arguments of ``_search_memory_key`` of the two 18:55 finale calls
(tests/fixtures/n1d-017-finale-key-1222.pkl.xz, captured by replaying the visit's town-arrival
checkpoint through ``choose_key``).
"""

import tests  # noqa: F401 -- isolate runtime paths

import lzma
import pickle
import unittest
from dataclasses import replace
from pathlib import Path

from hengbot.equipment_optimizer import optimizer_item_projection
from hengbot.warrior_optimization import _search_memory_key

FIXTURE = Path(__file__).parent / "fixtures" / "n1d-017-finale-key-1222.pkl.xz"
ROW_7, ROW_25 = pickle.loads(lzma.decompress(FIXTURE.read_bytes()))
ITEMS, INPUTS = 0, 5


def _key(arguments):
    return _search_memory_key(*arguments)[0]


def _with(arguments, index, value):
    return (*arguments[:index], value, *arguments[index + 1:])


class FinaleKeyAsReadTest(unittest.TestCase):
    def test_a_proficiency_point_is_the_same_key(self):
        # The recorded difference: the raw proficiency of the polearms, nothing else.
        raw_7 = {optimizer_item_projection(item) for item in ROW_7[ITEMS]}
        raw_25 = {optimizer_item_projection(item) for item in ROW_25[ITEMS]}
        self.assertEqual(len(raw_7 - raw_25), 3)
        self.assertEqual(sorted(p[6] for p in raw_7 - raw_25), [4574] * 3)
        self.assertEqual(sorted(p[6] for p in raw_25 - raw_7), [4575] * 3)
        self.assertEqual(_key(ROW_7), _key(ROW_25))

    def test_a_proficiency_past_a_to_hit_step_is_another_key(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the polearms' proficiency raised to 4600
        # (the next to-hit step), to show the key still follows what the search reads.
        def raised(item):
            if item.item.weapon_proficiency != 4574:
                return item
            return replace(item, item=replace(item.item, weapon_proficiency=4600))
        stepped = _with(ROW_7, ITEMS, tuple(raised(item) for item in ROW_7[ITEMS]))
        self.assertNotEqual(_key(stepped), _key(ROW_7))

    def test_a_heroism_on_the_board_hp_is_the_same_key(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: current_hp lowered by 10, the 18:47 worker
        # board's difference from its town board (found by the digest search; that worker job
        # was not kept on the server).
        inputs = ROW_7[INPUTS]
        self.assertIsNotNone(inputs.base_hp)
        heroic = _with(ROW_7, INPUTS, replace(inputs, current_hp=inputs.current_hp - 10))
        self.assertEqual(_key(heroic), _key(ROW_7))
        # Without a calibrated base HP the board's HP is the search's HP: another key.
        uncalibrated = _with(ROW_7, INPUTS, replace(inputs, base_hp=None))
        uncalibrated_heroic = _with(ROW_7, INPUTS, replace(
            inputs, base_hp=None, current_hp=inputs.current_hp - 10))
        self.assertNotEqual(_key(uncalibrated), _key(uncalibrated_heroic))


if __name__ == "__main__":
    unittest.main()
