"""store_potion_stock's copy of the shops' potion tables against the game source (2026-11-29).

Reads src/store/articles-on-sale.cpp (both tables) and src/sv-definition/sv-potion-types.h of the
Hengband tree this bot sits in; skipped when the tree is not beside it.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import re
import unittest
from pathlib import Path

from hengbot import store_potion_stock
from hengbot.model import STORE_BLACK, STORE_MAGIC, STORE_TEMPLE
from hengbot.policy_constants import HEAL_POTION_SVALS

STORE_NAMES = {"GENERAL": store_potion_stock.STORE_GENERAL, "TEMPLE": STORE_TEMPLE,
               "ALCHEMIST": store_potion_stock.STORE_ALCHEMIST}


def _source() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "src" / "store" / "articles-on-sale.cpp").is_file():
            return parent / "src"
    return None


SOURCE = _source()


@unittest.skipIf(SOURCE is None, "the Hengband source tree is not beside the bot")
class TableCopyTest(unittest.TestCase):

    def test_the_potion_kinds_of_both_tables(self):
        text = (SOURCE / "store" / "articles-on-sale.cpp").read_text(encoding="utf-8")
        found = {}
        for table in ("store_regular_sale_table", "store_sale_table"):
            start = text.index(table + " = {")
            current = None
            for line in text[start:text.index("};", start)].splitlines():
                if (match := re.search(r"StoreSaleType::(\w+)", line)) is not None:
                    current = match.group(1)
                for name in re.findall(r"ItemKindType::POTION, (SV_POTION_\w+)", line):
                    found.setdefault(current, set()).add(name)
        self.assertEqual({STORE_NAMES[name]: kinds for name, kinds in found.items()},
                         {store: set(kinds) for store, kinds in store_potion_stock.TABLE_POTIONS.items()})

    def test_the_sv_numbers(self):
        header = (SOURCE / "sv-definition" / "sv-potion-types.h").read_text(encoding="utf-8")
        numbers = {name: int(value) for name, value in re.findall(r"(SV_POTION_\w+) = (\d+)", header)}
        for name, value in store_potion_stock.POTION_SVALS.items():
            self.assertEqual(numbers[name], value, name)


class CanStockTest(unittest.TestCase):

    def test_healing_is_the_black_markets_only(self):
        self.assertFalse(store_potion_stock.can_stock_potion(STORE_TEMPLE, HEAL_POTION_SVALS))
        self.assertFalse(store_potion_stock.can_stock_potion(STORE_MAGIC, HEAL_POTION_SVALS))
        self.assertTrue(store_potion_stock.can_stock_potion(STORE_BLACK, HEAL_POTION_SVALS))

    def test_the_temple_stocks_cure_critical(self):
        self.assertTrue(store_potion_stock.can_stock_potion(
            STORE_TEMPLE, {store_potion_stock.POTION_SVALS["SV_POTION_CURE_CRITICAL"]}))


if __name__ == "__main__":
    unittest.main()
