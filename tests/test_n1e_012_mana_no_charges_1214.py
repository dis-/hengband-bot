"""n1-e life-012 (2026-12-14 20:00:22, town:blocked:survival-mana-no-charges, build bot-b0a76baa1).

A Unicorn's UN_POWER kick on 49F (decision 7013, turn 3535611, 「ザックからエネルギーが吸い取られた！」)
set the 10-wand staple 「謎の魔法棒 (239回分)」 to 0 charges (monster-eating.cpp process_un_power:
without magic mastery the whole stack's pval goes to 0).  The Zombie Magic-Eater turned hungry
(decision 7093), recalled, saw the Magic shop's page at decision 7098 (turn 3536415) and stopped:
the shelf held no Wand of Wonder, the Tower's recharge of ten empty wands cost 6000 gold against
1919, and once a staple is carried only the staple was food to buy.

Constructed from the capture (state.jsonl.gz, the store page of turn 3536415): the player (class
16, Zombie race 25, MANA food, Lv37, HP 750, gold 1919, hungry), the pack's staple (tval 65 sval
24, count 10, 0 charges, known) and the Magic shop's wand/staff rows with their tval, sval,
count, charges and price as the page showed them.  The other pack items (potions, scrolls, bolts)
and the page's books, rings and amulets are left out: none is a wand or a staff.
"""
import tests  # noqa: F401 -- runtime-file isolation

from dataclasses import replace
import unittest
from unittest import mock

from hengbot import magic_eater_devices, me_staff_sequence, morivant_tower
from hengbot.model import (
    Position, Snapshot, StoreState, STORE_MAGIC, SV_STAFF_IDENTIFY, TVAL_STAFF, TVAL_WAND,
)
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import FOOD_TYPE_MANA
from policy_fixtures import grid, item, player, store_item

ZOMBIE = 25
MAGIC_EATER = 16
SV_WAND_WONDER = 24

# The Magic shop's wand and staff rows at decision 7098 (turn 3536415).
SHELF = (
    ("e", TVAL_WAND, 8, 1, 10, 851, "スリープ・モンスターの魔法棒 (10回分)"),
    ("f", TVAL_WAND, 9, 1, 9, 820, "スロウ・モンスターの魔法棒 (9回分)"),
    ("g", TVAL_WAND, 10, 1, 15, 973, "パニック・モンスターの魔法棒 (15回分)"),
    ("h", TVAL_STAFF, 4, 1, 8, 3634, "テレポートの杖 (8回分)"),
    ("i", TVAL_STAFF, 4, 1, 7, 3504, "テレポートの杖 (7回分)"),
    ("j", TVAL_STAFF, SV_STAFF_IDENTIFY, 9, 21, 778, "鑑定の杖 (9x 21回分)"),
    ("k", TVAL_STAFF, SV_STAFF_IDENTIFY, 1, 11, 326, "鑑定の杖 (11回分) {50%引き}"),
    ("l", TVAL_STAFF, 6, 1, 7, 931, "解呪の杖 (7回分)"),
    ("m", TVAL_STAFF, 9, 2, 11, 1460, "周辺感知の杖 (2x 11回分)"),
    ("n", TVAL_STAFF, 9, 2, 8, 1326, "周辺感知の杖 (2x 8回分)"),
    ("o", TVAL_STAFF, 9, 1, 8, 995, "周辺感知の杖 (8回分) {25%引き}"),
    ("p", TVAL_STAFF, 12, 1, 8, 605, "トラップ感知の杖 (8回分)"),
    ("q", TVAL_STAFF, 14, 1, 10, 339, "透明物体感知の杖 (10回分)"),
    ("r", TVAL_STAFF, 15, 1, 8, 584, "邪悪存在感知の杖 (8回分)"),
)


def staple(charges=0):
    return item("f", TVAL_WAND, SV_WAND_WONDER, count=10, charges=charges, pval=charges,
                name=f"謎の魔法棒 ({charges}回分)")


def board(*, food=1500, gold=1919, charges=0):
    shelf = [store_item(letter, tval, sval, price=price, count=count, name=name,
                        charges=stack_charges, pval=stack_charges)
             for letter, tval, sval, count, stack_charges, price, name in SHELF]
    you = replace(player(38, 106, hp=750, max_hp=750, level=37, food=food,
                         food_type=FOOD_TYPE_MANA, gold=gold, class_id=MAGIC_EATER),
                  race_id=ZOMBIE)
    return Snapshot(you, {Position(38, 106): grid(38, 106)}, [],
                    inventory=[staple(charges)], town_flag=True, town_id=1,
                    store=StoreState(STORE_MAGIC, shelf, page_top=0))


# The staff sequence's absorption record in policy-state.json.gz (``_me_staff_sequence.absorbed``).
ABSORBED = {"staff:10": 69, "staff:12": 16, "staff:13": 39, "staff:15": 55, "staff:22": 8,
            "staff:5": 99, "staff:8": 70, "staff:9": 17, "wand:23": 9, "wand:6": 12}


def policy_with_empty_home():
    """The captured Home (current, no wand or staff in its 75 items) and absorption record."""
    policy = HengbotPolicy()
    policy._home_knowledge_current = True
    policy._home_knowledge_items = []
    me_staff_sequence.state(policy).absorbed = dict(ABSORBED)
    return policy


class DrainedStapleReliefTest(unittest.TestCase):
    def test_captured_tower_recharge_is_out_of_reach(self):
        # Ten empty Wands of Wonder: (10 * 24 - 0) * max(10, 250 // 10) = 6000 gold, the fares
        # on top; the purse held 1919.
        self.assertEqual(morivant_tower.recharge_cost(board()), 6000)

    def test_hungry_drained_staple_buys_cheapest_edible_device(self):
        policy = policy_with_empty_home()
        snapshot = board()
        relief = magic_eater_devices.drained_staple_relief(policy, snapshot)
        self.assertIsNotNone(relief)
        # The 326-gold Identify staff is cheaper, but ``_find_edible`` eats it only when weak.
        self.assertEqual((relief.tval, relief.sval, relief.price), (TVAL_STAFF, 14, 339))
        key = policy._shop(snapshot)
        self.assertEqual(policy.last_reason, "survival:buy-food")
        # Supervisor 2026-12-14 (n1e-food-substitute-1214): the substitute state's purchase comes
        # first and buys the device that meets the departure food, the 973-gold
        # パニック・モンスターの魔法棒 (15回分) on row g; the relief stays its fallback.
        self.assertEqual(key, "pg\r")

    def test_bought_device_is_what_the_hunger_eats(self):
        policy = policy_with_empty_home()
        snapshot = board()
        relief = magic_eater_devices.drained_staple_relief(policy, snapshot)
        bought = item("g", relief.tval, relief.sval, charges=relief.charges, name=relief.name)
        after = replace(snapshot, inventory=[staple(), bought], store=None)
        self.assertEqual(policy._find_edible(after).slot, "g")

    def test_weak_takes_the_cheaper_identify_staff(self):
        relief = magic_eater_devices.drained_staple_relief(policy_with_empty_home(), board(food=800))
        self.assertEqual((relief.sval, relief.price), (SV_STAFF_IDENTIFY, 326))

    def test_tower_that_feeds_the_staple_keeps_the_board(self):
        with mock.patch.object(me_staff_sequence, "tower_feeds_staple", return_value=True):
            self.assertIsNone(
                magic_eater_devices.drained_staple_relief(policy_with_empty_home(), board()))

    def test_no_relief_when_not_hungry_or_staple_charged_or_unaffordable(self):
        policy = policy_with_empty_home()
        self.assertIsNone(magic_eater_devices.drained_staple_relief(policy, board(food=5000)))
        self.assertIsNone(magic_eater_devices.drained_staple_relief(policy, board(charges=24)))
        self.assertIsNone(magic_eater_devices.drained_staple_relief(policy, board(gold=300)))


if __name__ == "__main__":
    unittest.main()
