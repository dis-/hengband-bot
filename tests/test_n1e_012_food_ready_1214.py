"""n1-e life-012 (2026-12-14 21:08:51, town:blocked:survival:food_ready, build bot-9099745c2).

After the restart at 21:08:26 the drained-staple relief (n1e-mana-no-charges-1214) bought the
透明物体感知の杖 (10回分) for 339 gold (decision 10) and ate one charge (decision 11, 「あと 9 回分の
魔力が残っている」).  The staff sequence opened its Tower fundraising run (decision 12,
me-staff:fundraise:travel-recharge:7440), the run went to the Yeek Cave 1F (decision 72), and at
decision 95 ``magic_eater.absorb_key`` absorbed that staff on the floor (「透明物体感知の杖 (9回分)の
魔力を取り込んだ。」).  With nothing edible left the run left the floor (decisions 97-107, gold 1045
unchanged), the sequence opened another run (decision 108), the mining departure refused it for the
food (``_fundraising_food_ready``) and the town end closed the set and stopped on food_ready
(decision 109).

Constructed from the capture (bot-decisions.jsonl.gz rows 95-96 and state.jsonl.gz): the player
(class 16, Zombie race 25, MANA food, Lv37, HP 750 full, gold 1045, food normal) on the Yeek Cave 1F
(dungeon 2, level 1), the pack's staple (tval 65 sval 24, count 10, 0 charges) and the staff
(tval 55 sval 14, 9 charges, known), and the staff sequence's absorption record from the earlier
capture's policy-state.json.gz.  The other pack items (potions, scrolls, bolts) are left out.

n1-e life-012 again (2026-12-14 22:43:23, town:blocked:survival:food_ready, build bot-2b88841a6):
the staff had been absorbed before that fix was live; after the restart (22:43:05) the stomach was
normal, so the hungry-only relief did not buy, and the departure leaf read Device charges for food
0/15 (no-actionable-supplier) with 1045 gold and ten empty Wands of Wonder (the Tower's recharge
6000 gold).  ``SubstituteFoodTest`` is built from that capture (state.jsonl.gz, the Magic shop's
page at turn 3538504): the player (gold 1045, food normal, in town 1), the pack's staple and the
shelf's wand and staff rows (tval, sval, count, charges, price as the page showed them; its books,
rings and amulets left out: none is food).  The town is the Outpost (floor.town_id 0).
"""
import tests  # noqa: F401 -- runtime-file isolation

from dataclasses import replace
import unittest
from unittest import mock

from hengbot import magic_eater, magic_eater_devices, me_device_policy, me_staff_sequence
from hengbot.model import (
    Position, Snapshot, StoreState, STORE_MAGIC, SV_STAFF_DESTRUCTION, SV_STAFF_IDENTIFY, TVAL_STAFF,
    TVAL_WAND,
)
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import FOOD_TYPE_MANA, MANA_FOOD_CHARGE_TARGET
from policy_fixtures import grid, item, player, store_item

ZOMBIE = 25
MAGIC_EATER = 16
SV_WAND_WONDER = 24
SV_STAFF_DETECT_INVISIBLE = 14
YEEK_CAVE = 2
ABSORBED = {"staff:10": 69, "staff:12": 16, "staff:13": 39, "staff:15": 55, "staff:22": 8,
            "staff:5": 99, "staff:8": 70, "staff:9": 17, "wand:23": 9, "wand:6": 12}


def staple(charges=0):
    return item("f", TVAL_WAND, SV_WAND_WONDER, count=10, charges=charges, pval=charges,
                name=f"謎の魔法棒 ({charges}回分)")


def staff(charges=9):
    return item("g", TVAL_STAFF, SV_STAFF_DETECT_INVISIBLE, charges=charges, pval=charges,
                name=f"透明物体感知の杖 ({charges}回分)")


def board(*, staple_charges=0, staff_charges=9):
    you = replace(player(20, 20, hp=750, max_hp=750, level=37, food=5000,
                         food_type=FOOD_TYPE_MANA, gold=1045, class_id=MAGIC_EATER),
                  race_id=ZOMBIE)
    return Snapshot(you, {Position(20, 20): grid(20, 20)}, [],
                    inventory=[staple(staple_charges), staff(staff_charges)],
                    floor_key=(YEEK_CAVE, 1, 0))


def policy_with_record():
    policy = HengbotPolicy()
    me_staff_sequence.state(policy).absorbed = dict(ABSORBED)
    return policy


class DrainedStapleFoodNotAbsorbedTest(unittest.TestCase):
    def test_drained_staple_keeps_its_only_food_from_absorption(self):
        policy = policy_with_record()
        snapshot = board()
        self.assertIsNone(me_device_policy.absorb_candidate(policy, snapshot))
        self.assertIsNone(magic_eater.absorb_key(policy, snapshot, []))
        # The kept staff stays what the hunger eats.
        hungry = replace(snapshot, player=replace(snapshot.player, food_state="hungry"))
        self.assertEqual(policy._find_edible(hungry).slot, "g")

    def test_staple_that_meets_the_food_target_lets_the_staff_be_absorbed(self):
        policy = policy_with_record()
        snapshot = board(staple_charges=MANA_FOOD_CHARGE_TARGET)
        self.assertEqual(me_device_policy.absorb_candidate(policy, snapshot).slot, "g")
        self.assertEqual(magic_eater.absorb_key(policy, snapshot, []), "Gg")

    def test_staple_short_by_one_still_keeps_the_first_food_device(self):
        # drained_staple_food keeps carried devices up to the charges the staple lacks; a staple
        # at 14 lacks 1, and the first carried food device covers it, so that device is kept.
        policy = policy_with_record()
        snapshot = board(staple_charges=MANA_FOOD_CHARGE_TARGET - 1)
        self.assertIsNone(me_device_policy.absorb_candidate(policy, snapshot))


# The Magic shop's wand and staff rows at turn 3538504 (22:43:15, decision 28).
SHELF_2243 = (
    ("e", TVAL_WAND, 8, 1, 10, 844, "スリープ・モンスターの魔法棒 (10回分)"),
    ("f", TVAL_WAND, 9, 1, 9, 812, "スロウ・モンスターの魔法棒 (9回分)"),
    ("g", TVAL_WAND, 10, 1, 15, 965, "パニック・モンスターの魔法棒 (15回分)"),
    ("h", TVAL_STAFF, 4, 1, 8, 3603, "テレポートの杖 (8回分)"),
    ("i", TVAL_STAFF, 4, 1, 7, 3474, "テレポートの杖 (7回分)"),
    ("j", TVAL_STAFF, SV_STAFF_IDENTIFY, 9, 21, 772, "鑑定の杖 (9x 21回分)"),
    ("k", TVAL_STAFF, SV_STAFF_IDENTIFY, 1, 11, 324, "鑑定の杖 (11回分) {50%引き}"),
    ("l", TVAL_STAFF, 6, 1, 7, 924, "解呪の杖 (7回分)"),
    ("m", TVAL_STAFF, 9, 2, 11, 1447, "周辺感知の杖 (2x 11回分)"),
    ("n", TVAL_STAFF, 9, 2, 8, 1315, "周辺感知の杖 (2x 8回分)"),
    ("o", TVAL_STAFF, 9, 1, 8, 986, "周辺感知の杖 (8回分) {25%引き}"),
    ("p", TVAL_STAFF, 12, 1, 8, 599, "トラップ感知の杖 (8回分)"),
    ("q", TVAL_STAFF, 15, 1, 8, 579, "邪悪存在感知の杖 (8回分)"),
)
SV_WAND_SCARE_MONSTER = 10


def town_board(*, gold=1045, wands=10, staple_charges=0, extra=(), shop=True):
    shelf = [store_item(letter, tval, sval, price=price, count=count, name=name,
                        charges=charges, pval=charges)
             for letter, tval, sval, count, charges, price, name in SHELF_2243]
    you = replace(player(38, 106, hp=750, max_hp=750, level=37, food=5000,
                         food_type=FOOD_TYPE_MANA, gold=gold, class_id=MAGIC_EATER),
                  race_id=ZOMBIE)
    pack = [item("f", TVAL_WAND, SV_WAND_WONDER, count=wands, charges=staple_charges,
                 pval=staple_charges, name=f"謎の魔法棒 ({staple_charges}回分)"), *extra]
    return Snapshot(you, {Position(38, 106): grid(38, 106)}, [],
                    inventory=pack, town_flag=True, town_id=0,
                    store=StoreState(STORE_MAGIC, shelf, page_top=0) if shop else None)


def scare_wand(charges=15):
    return item("g", TVAL_WAND, SV_WAND_SCARE_MONSTER, charges=charges, pval=charges,
                name=f"パニック・モンスターの魔法棒 ({charges}回分)")


def town_policy():
    """The captured Home (current, no wand or staff) and absorption record."""
    policy = policy_with_record()
    policy._home_knowledge_current = True
    policy._home_knowledge_items = []
    return policy


class SubstituteFoodTest(unittest.TestCase):
    def test_captured_board_is_the_substitute_state_and_the_shelf_supplies_food(self):
        policy = town_policy()
        snapshot = town_board()
        self.assertTrue(magic_eater_devices.staple_substitute_state(policy, snapshot))
        food = policy._supply_ledger(snapshot, policy._planned_depth())["food"]
        self.assertEqual((food.count, food.required_departure), (0, MANA_FOOD_CHARGE_TARGET))
        # The leaf has an actionable supplier: the Magic shop's page sells food.
        self.assertTrue(food.obtainable)

    def test_town_buys_the_cheapest_substitute_that_meets_the_leaf_one_unit(self):
        policy = town_policy()
        snapshot = town_board()
        ware = policy._mana_food_purchase(snapshot)
        # The 965-gold 15-charge wand, not the 579-gold 8-charge staff that would leave 466 gold
        # and no second device the purse pays.
        self.assertEqual((ware.letter, ware.price), ("g", 965))
        self.assertEqual(policy._purchase_quantity(snapshot, ware), 1)

    def test_bought_substitute_meets_the_leaf_and_stays_food(self):
        policy = town_policy()
        snapshot = town_board(extra=(scare_wand(),), shop=False)
        food = policy._supply_ledger(snapshot, policy._planned_depth())["food"]
        self.assertGreaterEqual(food.count, food.required_departure)
        self.assertTrue(policy._food_ready(snapshot))
        wand = snapshot.inventory[1]
        # Nothing absorbs, sells or shelves it while the state holds; the hunger eats it.
        self.assertTrue(magic_eater_devices.drained_staple_food(policy, snapshot, wand))
        self.assertIsNone(me_device_policy.absorb_candidate(policy, snapshot))
        self.assertFalse(me_device_policy.absorbed_in_town(policy, snapshot, wand))
        self.assertEqual(policy._retention_surplus(snapshot, wand), 0)
        hungry = replace(snapshot, player=replace(snapshot.player, food_state="hungry"))
        self.assertEqual(policy._find_edible(hungry).slot, "g")

    def test_empty_staple_stack_past_two_wands_is_sold(self):
        policy = town_policy()
        snapshot = town_board()
        sale = policy._find_device_sale(snapshot)
        self.assertIsNotNone(sale)
        self.assertEqual(sale.slot, "f")
        self.assertEqual(policy._retention_surplus(snapshot, sale), 8)
        # Only the staple's own stack: an empty Staff of *Destruction* (owner: never sold) and an
        # empty Wand of Wonder of another stack are not this sale's.
        empty_destruction = item("h", TVAL_STAFF, SV_STAFF_DESTRUCTION, count=2, charges=0, pval=0,
                                 name="*破壊*の杖 (0回分)")
        other_wonder = item("i", TVAL_WAND, SV_WAND_WONDER, count=3, charges=0, pval=0,
                            name="謎の魔法棒 (0回分)")
        board_with = town_board(extra=(empty_destruction, other_wonder))
        self.assertFalse(magic_eater_devices.staple_surplus_for_sale(policy, board_with, empty_destruction))
        self.assertFalse(magic_eater_devices.staple_surplus_for_sale(policy, board_with, other_wonder))

    def test_gold_below_every_device_leaves_the_surplus_sale_as_the_answer(self):
        policy = town_policy()
        snapshot = town_board(gold=300)
        self.assertIsNone(policy._mana_food_purchase(snapshot))
        self.assertEqual(policy._find_device_sale(snapshot).slot, "f")
        # Two wands: no surplus to sell and no device paid; once the page was seen the leaf has
        # no supplier (reported, no existing answer).
        two = town_board(gold=300, wands=2)
        self.assertIsNone(policy._find_device_sale(two))
        policy._set_town_store_attempted(STORE_MAGIC, two.turn, "survival-food-unavailable")
        self.assertFalse(policy._supply_ledger(two, policy._planned_depth())["food"].obtainable)

    def test_outside_the_state_the_staple_alone_is_food(self):
        policy = town_policy()
        with mock.patch.object(me_staff_sequence, "tower_recharge_affordable", return_value=True):
            snapshot = town_board(extra=(scare_wand(),))
            self.assertFalse(magic_eater_devices.staple_substitute_state(policy, snapshot))
            self.assertEqual(policy._count_mana_food_uses(snapshot), 0)
            self.assertIsNone(policy._mana_food_purchase(snapshot))
            self.assertNotEqual(getattr(policy._find_device_sale(snapshot), "slot", None), "f")
        # A staple at the departure food (the Tower's recharge done): no substitute food.
        charged = town_board(wands=2, staple_charges=48, extra=(scare_wand(),), shop=False)
        self.assertFalse(magic_eater_devices.staple_substitute_state(policy, charged))
        self.assertEqual(policy._count_mana_food_uses(charged), 48)
        self.assertFalse(magic_eater_devices.drained_staple_food(policy, charged, charged.inventory[1]))


if __name__ == "__main__":
    unittest.main()
