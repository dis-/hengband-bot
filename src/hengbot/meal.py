"""An ordinary eater's meal: what to eat, and when a meal goes on past "hungry".

Supervisor 2026-12-03 (n1-b life-427, Klackon Magic-Eater Lv42; owner 「n1-bは空腹で死にそう。
弱い食料を大量に持ってるからそういうことになるんじゃないのか」): the bot ate the pack's first
food item (Jerky, 1500) each time the board turned hungry (food below PY_FOOD_ALERT 2000), so it
lived just above the hungry line; a global-map walk then reached "weak" within about 10000 game
turns.  The rule now:

* a meal starts when the board is hungry (or worse) and goes on until ``MEAL_TARGET`` nutrition
  has been eaten or the board reads full;
* each bite is the strongest carried food that cannot pass the gorged line (PY_FOOD_MAX 15000)
  from the top of the board's food band (``BAND_TOP``): a Waybread from hungry, at most a Ration
  from normal, nothing from full;
* before '<' to the global map (``before_global``) the meal goes on to full: a global-map step
  digests 132 player turns (zul_trip.GLOBAL_STEP_PLAYER_TURNS).

The eaten nutrition is observed, not assumed: the drop of the pack's food value
(food_supply.carried_food_value) between two consecutive boards outside a store whose game turn
advanced (a sale or a home deposit is made on a store page).
A mana eater (food_type MANA) keeps its device-charge food untouched (policy_supply._find_edible).
"""
from __future__ import annotations

from dataclasses import dataclass

from hengbot import food_supply
from hengbot.policy_constants import FOOD_MIN_SVAL, FOOD_TYPE_MANA

# src/player/digestion-processor.h:5-9.
PY_FOOD_MAX = 15000
PY_FOOD_FULL = 10000
PY_FOOD_ALERT = 2000
PY_FOOD_WEAK = 1000
PY_FOOD_FAINT = 500
# The highest food value each exported state can stand for (bot-json-output.cpp food_state).
BAND_TOP = {"fainting": PY_FOOD_FAINT, "weak": PY_FOOD_WEAK, "hungry": PY_FOOD_ALERT,
            "normal": PY_FOOD_FULL}
# Supervisor 2026-12-03: from hungry eat about one Waybread's worth (7500) in total.
MEAL_TARGET = 7500


@dataclass
class Meal:
    active: bool = False
    eaten: int = 0
    food_value: int | None = None  # the pack's food value on the last observed board
    turn: int | None = None
    outside: bool = False  # the last observed board was outside a store


def _state(policy) -> Meal:
    meal = getattr(policy, "_meal", None)
    if meal is None:
        meal = policy._meal = Meal()
    return meal


def ordinary(snapshot) -> bool:
    return snapshot.player.food_type != FOOD_TYPE_MANA


def observe(policy, snapshot) -> None:
    """Every decision: start, count and end the meal from the board."""
    meal = _state(policy)
    if not ordinary(snapshot):
        meal.active, meal.eaten = False, 0
        return
    value = food_supply.carried_food_value(snapshot.inventory)
    outside = snapshot.store is None
    # Only a drop between two boards outside a store is eaten: a sale or a home deposit leaves
    # the pack on a store page.
    if (meal.active and meal.food_value is not None and outside and meal.outside
            and meal.turn is not None and snapshot.turn > meal.turn and value < meal.food_value):
        meal.eaten += meal.food_value - value
    meal.food_value, meal.turn, meal.outside = value, snapshot.turn, outside
    state = snapshot.player.food_state
    if state not in BAND_TOP or (meal.active and meal.eaten >= MEAL_TARGET):
        meal.active, meal.eaten = False, 0  # full or gorged, or the meal is eaten
    elif snapshot.player.hungry and not meal.active:
        meal.active, meal.eaten = True, 0


def choose(snapshot):
    """The strongest carried food that cannot pass the gorged line from this board, or None."""
    top = BAND_TOP.get(snapshot.player.food_state)
    if top is None:
        return None
    room = PY_FOOD_MAX - top
    foods = [item for item in snapshot.inventory
             if item.is_food and item.aware and item.sval >= FOOD_MIN_SVAL]
    valued = [item for item in foods if 0 < food_supply.food_value(item) <= room]
    if valued:
        return max(valued, key=food_supply.food_value)  # the first of equals, in pack order
    # Food the nutrition table does not know: the first, as before (one bite, hungry only).
    unknown = [item for item in foods if food_supply.food_value(item) <= 0]
    return unknown[0] if unknown and snapshot.player.hungry else None


def due(policy, snapshot, *, before_global: bool = False) -> bool:
    """Whether an ordinary eater eats on this board (hungry, or a meal still under way)."""
    if not ordinary(snapshot):
        return snapshot.player.hungry
    player = snapshot.player
    if player.hungry:
        return True
    if player.food_state != "normal":
        return False
    return before_global or _state(policy).active


def continues(policy, snapshot) -> bool:
    """A meal under way past "hungry" with a bite that fits (the starvation gate's extra bite).

    Not in town: a board past "hungry" there is mid-errand (an atomic Home withdraw, an equipment
    swap, a batch), and the extra bite would cut into it (supervisor 2026-12-03, n1-a life-546's
    recorded visit).  The hungry bite in town is unchanged; the meal goes on at the first quiet
    dungeon board after the town, and a '<' to the global map eats to full first (``due``
    ``before_global``).
    """
    return (ordinary(snapshot) and not snapshot.in_town and not snapshot.player.hungry
            and due(policy, snapshot) and choose(snapshot) is not None)
