"""meal: the ordinary eater's meal (supervisor 2026-12-03, n1-b life-427).

From hungry the meal eats about MEAL_TARGET (7500) nutrition, strongest bite first, each bite one
that cannot pass the gorged line from the top of the board's food band; it ends when eaten or full.
The boards here are CONSTRUCTED (SimpleNamespace stand-ins carrying only what meal reads).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from types import SimpleNamespace

from hengbot import meal
from hengbot.model import TVAL_FOOD

JERKY, RATION, WAYBREAD = 33, 35, 37


def food(slot, sval, count):
    return SimpleNamespace(slot=slot, tval=TVAL_FOOD, sval=sval, count=count, aware=True,
                           is_food=True)


def board(state, pack, turn, store=None):
    hungry = state in {"hungry", "weak", "fainting"}
    player = SimpleNamespace(food_state=state, food_type=0, hungry=hungry)
    return SimpleNamespace(player=player, inventory=pack, turn=turn, store=store)


class MealTest(unittest.TestCase):
    def test_the_bite_is_the_strongest_that_cannot_pass_gorged(self):
        pack = [food("a", JERKY, 24), food("b", RATION, 2), food("c", WAYBREAD, 6)]
        self.assertEqual(meal.choose(board("hungry", pack, 1)).sval, WAYBREAD)
        self.assertEqual(meal.choose(board("weak", pack, 1)).sval, WAYBREAD)
        self.assertEqual(meal.choose(board("normal", pack, 1)).sval, RATION)  # 10000 + 5000
        self.assertIsNone(meal.choose(board("full", pack, 1)))
        self.assertEqual(meal.choose(board("normal", pack[2:], 1)), None)  # 10000 + 7500 > 15000

    def test_jerky_only_meal_eats_five_from_hungry(self):
        policy = SimpleNamespace()
        count, state, turn, bites = 24, "hungry", 100, 0
        while True:
            snapshot = board(state, [food("a", JERKY, count)], turn)
            meal.observe(policy, snapshot)
            if not meal.due(policy, snapshot) or meal.choose(snapshot) is None:
                break
            count, bites, turn = count - 1, bites + 1, turn + 10
            state = "normal"  # 1900 + 1500 is past the hungry line
        self.assertEqual(bites, 5)  # 7500 / 1500
        self.assertFalse(policy._meal.active)

    def test_full_ends_the_meal_and_a_store_drop_is_not_eaten(self):
        policy = SimpleNamespace()
        meal.observe(policy, board("hungry", [food("a", JERKY, 10)], 1))
        meal.observe(policy, board("normal", [food("a", JERKY, 4)], 2, store=object()))  # sold
        self.assertEqual(policy._meal.eaten, 0)
        self.assertTrue(meal.due(policy, board("normal", [food("a", JERKY, 4)], 3)))
        meal.observe(policy, board("full", [food("a", JERKY, 3)], 4))
        self.assertFalse(policy._meal.active)
        self.assertFalse(meal.due(policy, board("normal", [food("a", JERKY, 3)], 5)))

    def test_before_the_global_map_the_meal_goes_on_to_full(self):
        policy = SimpleNamespace()
        snapshot = board("normal", [food("a", JERKY, 3)], 1)
        meal.observe(policy, snapshot)
        self.assertFalse(meal.due(policy, snapshot))
        self.assertTrue(meal.due(policy, snapshot, before_global=True))


if __name__ == "__main__":
    unittest.main()
