"""The reward artifact as the gear search weighs it (quest_reward_item), against the game's data.

lib/edit/ArtifactDefinitions.jsonc id 63 (シヴァの化身の, base 軟革ブーツ tval 30 sval 2) as
src/artifact/fixed-art-generator.cpp makes it: pval = parameter_value 4 (fixed-art-generator.cpp:222),
ac / to_h / to_d / to_a from base_ac / hit_bonus / damage_bonus / ac_bonus, the flags by their numbers in
src/object-enchant/tr-types.h (TR_DEX 3, TR_SPEED 12, TR_SUST_DEX 35, TR_FREE_ACT 46, TR_RES_NEXUS 61,
TR_LEVITATION 76).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import re
import unittest
from pathlib import Path

from hengbot import quest_reward_item, quest_value
from hengbot.store_sale import _value_knowledge

TR_TYPES = next((root / "src" / "object-enchant" / "tr-types.h" for root in Path(__file__).resolve().parents
                 if (root / "src" / "object-enchant" / "tr-types.h").is_file()), Path("tr-types.h"))


class RewardRowTest(unittest.TestCase):

    def test_shivas_boots(self):
        row = quest_reward_item.reward_row(63)
        self.assertEqual((row.tval, row.sval, row.pval), (30, 2, 4))
        self.assertEqual((row.ac, row.to_h, row.to_d, row.to_a, row.weight), (4, 5, 5, 16, 20))
        self.assertEqual(row.known_flags, frozenset({3, 12, 35, 46, 61, 76}))
        self.assertTrue(row.is_artifact and row.is_equipment and row.known and row.fully_known)
        self.assertEqual(row.name, "★シヴァの化身の軟革ブーツ")

    def test_an_unknown_artifact_has_no_row(self):
        self.assertIsNone(quest_reward_item.reward_row(100000))

    def test_the_flag_numbers_are_the_headers(self):
        if not TR_TYPES.is_file():
            self.skipTest("the game source is not beside this checkout")
        enum = TR_TYPES.read_text(encoding="utf-8").split("enum tr_type : int {")[1].split("};")[0]
        header = {name: int(number) for name, number in re.findall(r"TR_(\w+)\s*=\s*(\d+)", enum)}
        numbers = _value_knowledge()["flag_numbers"]
        for name in ("DEX", "SPEED", "SUST_DEX", "FREE_ACT", "RES_NEXUS", "LEVITATION"):
            self.assertEqual(numbers[name], header[name], name)

    def test_the_table_names_the_town_rewards(self):
        table = quest_value.load()
        self.assertEqual(table.quests[33].reward_artifact, 63)
        self.assertEqual(table.quests[32].reward_artifact, 1)
        self.assertIsNone(table.quests[25].reward_artifact)

    def test_out_of_town_it_is_never_worn(self):
        class Snapshot:
            in_town = False

        class Policy:
            def _shelf_candidate_worn(self, snapshot, row):
                raise AssertionError("asked out of town")

        self.assertFalse(quest_reward_item.worn(Policy(), Snapshot(), 63))


if __name__ == "__main__":
    unittest.main()
