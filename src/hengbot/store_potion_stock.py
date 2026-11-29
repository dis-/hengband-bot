"""Which town shop's shelf tables can hold a potion kind (store/articles-on-sale.cpp).

2026-11-29 (supervisor, n1-b life-423): the town's quest-healing errand walked to the Temple for
Potions of Healing, which no Temple table holds: the Temple, the General Store and the Alchemist
stock only the kinds of their two tables (``store_regular_sale_table`` and ``store_sale_table``,
src/store/articles-on-sale.cpp:29-103 and 104-540); the Black Market stocks any kind (its own
random roll, store-owner.cpp); the other shops' tables hold no potion.

The kinds are copied from the two tables with their sv numbers (src/sv-definition/
sv-potion-types.h); tests/test_store_potion_stock reads both C++ files and checks the copy.
"""
from __future__ import annotations

from hengbot.model import STORE_ALCHEMIST, STORE_BLACK, STORE_GENERAL, STORE_TEMPLE

# sv-potion-types.h numbers of the kinds the tables name.
POTION_SVALS = {
    "SV_POTION_WATER": 0,
    "SV_POTION_RESIST_HEAT": 30,
    "SV_POTION_RESIST_COLD": 31,
    "SV_POTION_HEROISM": 32,
    "SV_POTION_CURE_LIGHT": 34,
    "SV_POTION_CURE_SERIOUS": 35,
    "SV_POTION_CURE_CRITICAL": 36,
    "SV_POTION_RESTORE_EXP": 41,
    "SV_POTION_RES_STR": 42,
    "SV_POTION_RES_INT": 43,
    "SV_POTION_RES_WIS": 44,
    "SV_POTION_RES_DEX": 45,
    "SV_POTION_RES_CON": 46,
    "SV_POTION_RES_CHR": 47,
}

# The potion kinds of each shop's two tables together (articles-on-sale.cpp).
TABLE_POTIONS = {
    STORE_GENERAL: ("SV_POTION_WATER",),
    STORE_TEMPLE: ("SV_POTION_CURE_CRITICAL", "SV_POTION_CURE_LIGHT", "SV_POTION_CURE_SERIOUS",
                   "SV_POTION_HEROISM", "SV_POTION_RESIST_COLD", "SV_POTION_RESIST_HEAT",
                   "SV_POTION_RESTORE_EXP"),
    STORE_ALCHEMIST: ("SV_POTION_RES_CHR", "SV_POTION_RES_CON", "SV_POTION_RES_DEX",
                      "SV_POTION_RES_INT", "SV_POTION_RES_STR", "SV_POTION_RES_WIS"),
}


def can_stock_potion(store_type: int, svals) -> bool:
    """Whether ``store_type``'s shelf can hold a potion of any of ``svals``."""
    if store_type == STORE_BLACK:
        return True
    names = TABLE_POTIONS.get(store_type, ())
    return any(POTION_SVALS[name] in svals for name in names)
