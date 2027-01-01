"""The Home's spare copies of the character's own third and fourth books pay for a gold shortage.

n1-b life-476 (Warrior-Mage Lv47, 64F) 2026-12-30 21:00-22:29: 24 round trips to the Yeek cave 1F
for some 134 gold each in a ``departure-shortage`` set, with 12 [カオス魔導] (cost 25,000) and 29
[秘術大全] at Home.  The cash sale refused the rows because the retention keeps a copy of whatever
stack it is asked about, their cast binding ({@mg!k}) could not take a sale tag, and the open set was
not one the Home's sale could end.

Fixed: the copies past the Home's keep are the ware (home_supply_cap ``spare_book_units``), the tag is
written beside the binding (policy_shop ``_sale_tag_admitted``), and the set yields to the sale
(toolless_set ``SALE_CAUSES``).

Recorded (tests/extract_spare_book_sale_1230_fixture.py).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import fundraising_route, home_cash_sale, home_supply_cap, toolless_set
from hengbot.model import SV_STAFF_IDENTIFY, TVAL_STAFF
from hengbot.policy_constants import STORE_MAGIC
from test_toolless_set_1226_recorded import Visit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-476-spare-book-sale-1230"
HOME_WALK = "\x1b`n(."
MAGIC_WALK = "\x1b`n&."
CHAOS_THIRD = (93, 2)     # [カオス魔導]
ARCANE_FOURTH = (96, 3)   # [秘術大全]
ARCANE_THIRD = (96, 2)    # [大秘術], one carried under the same name


@contextlib.contextmanager
def visit():
    with TemporaryDirectory(ignore_cleanup_errors=True) as raw:
        yield Visit(FIXTURE, Path(raw))


def home_row(policy, kind):
    return next(item for item in policy._home_knowledge_items if (item.tval, item.sval) == kind)


def with_books(board, book, count, inscription):
    """``board`` with ``count`` of the Home's ``book`` in the pack, in the game's order."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the taken books in the pack, their sale tag
    index = next(i for i, item in enumerate(board.inventory) if (item.tval, item.sval) == (93, 1)) + 1
    taken = replace(board.inventory[index - 1], sval=book.sval, count=count, inscription=inscription,
                    name=book.name.replace("@mg!k", inscription))
    pack = [*board.inventory[:index], taken, *board.inventory[index:]]
    return replace(board, inventory=[
        replace(item, slot=chr(ord("a") + i)) for i, item in enumerate(pack)])


class SpareBookSaleTest(unittest.TestCase):
    def test_the_departure_shortage_set_yields_to_the_spare_books(self):
        with visit() as replayed:
            policy = replayed.policy
            self.assertEqual((policy._fundraising_mode, policy._fundraising_cause),
                             ("scavenge", fundraising_route.DEPARTURE_SHORTAGE))
            rows = list(replayed.rows(3))
            self.assertEqual([(row[0]["key"], row[0]["reason"]) for row in rows], [
                (HOME_WALK, "shop:travel"), ("\x1b", "home:identify-staff-reserve-no-pack-space"),
                (MAGIC_WALK, "shop:travel")])   # live: a potion of 27 gold, then 1F again
            self.assertIn("<mining-set-closed> toolless next=home-sale gold=332",
                          replayed.output.getvalue())
            self.assertIsNone(policy._fundraising_mode)
            # 9 of the 10 past the keep: what the pack's weight admits.
            self.assertEqual(rows[2][1:3], (
                "5pg9\r\x1b", "home-errand:atomic-withdraw:full-home-sale"))

    def test_only_the_copies_past_the_keep_are_wares(self):
        with visit() as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            units = {kind: home_supply_cap.spare_book_units(policy, board, home_row(policy, kind))
                     for kind in (CHAOS_THIRD, ARCANE_FOURTH, ARCANE_THIRD)}
            self.assertEqual(units, {CHAOS_THIRD: 10, ARCANE_FOURTH: 27, ARCANE_THIRD: 0})
            rows = home_cash_sale.wares(policy, board, policy._home_knowledge_items)
            kinds = [(entry[0][0].tval, entry[0][0].sval) for entry in rows]
            self.assertEqual(kinds[:2], [CHAOS_THIRD, ARCANE_FOURTH])
            # Since 2027-01-01 the Home's Identify staffs past their keep follow: the 332 gold does
            # not pay what the departure lacks.
            self.assertEqual(set(kinds[2:]), {(TVAL_STAFF, SV_STAFF_IDENTIFY)})
            for (candidate, store, _value), _row in rows[:2]:
                self.assertEqual(store, STORE_MAGIC)
                self.assertLessEqual(candidate.count, units[candidate.tval, candidate.sval])
            # The whole row, its last two copies in it, is still no ware.
            self.assertIsNone(policy._home_full_sale_candidate(board, home_row(policy, CHAOS_THIRD)))

    def test_the_taken_books_are_tagged_beside_their_binding_and_sold(self):
        with visit() as replayed:
            policy = replayed.policy
            for _recorded, supply in replayed.steps[:2]:
                post(policy, replayed.decide(supply()))
            outside = replayed.steps[2][1]()
            take = replayed.decide(outside)
            self.assertEqual(take, "5pg9\r\x1b")
            post(policy, take)
            book = home_row(policy, CHAOS_THIRD)
            # The first read of a newly carried book's spell list (turn-free, realm_spell_book
            # ``resume_read_key``), then the walk.
            post(policy, replayed.decide(with_books(outside, book, 9, "@mg!k")))
            walk = replayed.decide(with_books(outside, book, 9, "@mg!k"))
            self.assertEqual(walk, MAGIC_WALK)
            post(policy, walk)
            shop = replayed.steps[3][1]()
            self.assertEqual(shop.store.store_type, STORE_MAGIC)
            tag = replayed.decide(with_books(shop, book, 9, "@mg!k"))
            self.assertEqual((tag, policy.last_reason), ("{e@mg!k@0\r", "shop:in-store-inscribe"))
            post(policy, tag)
            sale = replayed.decide(with_books(shop, book, 9, "@mg!k@0"))
            self.assertEqual((sale, policy.last_reason), ("d09\ry", "shop:in-store-sell"))

    def test_the_sale_ended_the_shortage_set_stays(self):
        with visit() as replayed:
            policy = replayed.policy
            board = replayed.steps[0][1]()
            home_cash_sale._state(policy)["ended"] = policy._town_visit_epoch
            self.assertFalse(toolless_set.settle(policy, board))
            self.assertEqual(policy._fundraising_mode, "scavenge")


if __name__ == "__main__":
    unittest.main()
