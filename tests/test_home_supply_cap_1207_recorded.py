"""The supply surplus of a nearly full Home (supervisor 2026-12-07, home_supply_cap), on n1-a
life-546's recorded Home of 240 of 240 rows.

n1-a life-546 2026-12-07: every town visit ended with nothing deposited; the cap tidy found nothing
to shed because the supplies' spares had no cap (owner 2026-11-19 「上限を置かない」).  19 of the 240
rows held 1,832 Potions of Speed.  Supervisor 2026-12-07 (a refinement of 11-19 for a nearly full
Home only): from capacity - 10 rows the tidy also sells the supply rows past their kind's keep
(consumables max(99, 3 x the carry target), own realm books 2 spares, carried devices 2 spares)
until the Home is under capacity - 20, the kinds that free the most rows first; never what the hard
exclusions keep.

Recorded: tests/fixtures/n1a-546-homefull-destroy-1207 and the policy of
tests/test_n1a_546_homefull_destroy_1207_recorded.py (``restored``, its DECLARED RECONSTRUCTED
arrival).  Two simulated visits (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores'
observable effects only):

1. the visit from decision 964's board (227.5 lb carried, MP full as in the 546 test): the
   full-Home relief sells three rows of 99 Potions of Speed, the deposits take the freed rows,
   and the cap tidy sells seven more (240 -> 232 rows);
2. DECLARED CONSTRUCTED: the next arrival -- the recorded last dungeon board 100,000 game turns
   later, then the town board the first visit left (no recall, the arrival cell of decision 964),
   the Home shelf and the store pages as the first visit left them (the Home list asked again):
   nothing of the shed kind comes back.

The revert proofs run the first visit again with one hunk reverted (a patch each).

DECLARED CONSTRUCTED: a sale pays ``item_fate.sale_value`` a unit (the bot's own known value of the
kind; the store's offer is not modelled), so the stage deadlines see the gold of each sale.

Held at the recorded rod keepers (tests/support/whole_rod_stacks.py, DECLARED CONSTRUCTED): the
character carries 28 Rods of Teleport Other and 11 Rods of Detection (the 546 fixture of
2026-12-07), past the keepers' counts of 2026-12-11 (1 and 3); under them the rods are surplus that the relief sells first, which is
tests/test_n1a_546_rod_hoard_1211_recorded.py's subject, not this one's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import types
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import home_cap, home_supply_cap, item_fate, optional_stock, policy_home
from hengbot.home_full_relief import HomeFullRelief, relief_of
from hengbot.model import (
    SV_POTION_RESIST_COLD, SV_POTION_RESTORE_MANA, SV_POTION_SPEED, SV_STAFF_DESTRUCTION,
    TVAL_POTION, TVAL_ROD, TVAL_STAFF, parse_snapshot,
)
from hengbot.never_dispose import kept_staff
from support.town_visit_sim import TownVisit, post
from support import whole_rod_stacks
from test_n1a_546_homefull_destroy_1207_recorded import BOARDS, LEFT_TOWN, STOPPING, board, restored

SPEED = (TVAL_POTION, SV_POTION_SPEED)
TVAL_REALM_BOOK, TVAL_OTHER_BOOK = 91, 90
LIMIT = 300
LATER = 100000  # game turns between the visits (DECLARED CONSTRUCTED)


def speed(item):
    return (item.tval, item.sval) == SPEED


def _run(policy, visit, stop=None):
    """Drive ``visit`` to its departure (True) or ``stop``; ``visit.tidy_takes`` lists the cap
    tidy's takes (name, count: the takes decided while the relief has ``cap`` set)."""
    visit.tidy_takes = []
    for _ in range(LIMIT):
        _board, key = visit.decide()
        if (policy.last_reason or "").startswith(LEFT_TOWN) or visit.raw["player"]["recalling"]:
            return True
        if not key:
            continue
        relief = relief_of(policy)
        events = len(visit.events)
        following = visit.reply(key)
        if relief is not None and relief.cap:
            visit.tidy_takes += [event[1:3] for event in visit.events[events:]
                                 if event[0] == "withdraw"]
        post(policy, key)
        visit.raw = following
        if key.startswith("~9"):
            visit.consume_home_answer()
        if stop is not None and stop(visit):
            return False
    return False


def _sold(visit, name):
    return [event for event in visit.events if event[0] == "sell" and event[2].startswith(name)]


def first_visit(patch=None, shelf_edit=None, stop=None):
    """The visit from decision 964's board, under ``patch`` (a context), from a fresh restore:
    (policy, visit, left, driver, holder, price)."""
    policy, driver, holder = restored()
    arrival = board(policy, "overweight")
    prices = {}
    for item in (*policy._home_knowledge_items, *arrival.inventory):
        prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))

    def price(item):  # DECLARED CONSTRUCTED (module docstring)
        return prices.get((item["tval"], item["sval"]), 0)
    raw = copy.deepcopy(BOARDS["overweight"])
    raw["player"]["mp"] = raw["player"]["max_mp"]  # DECLARED CONSTRUCTED (546 test)
    shelf = copy.deepcopy(BOARDS["knowledge"]["knowledge"]["items"])
    if shelf_edit is not None:
        shelf = shelf_edit(shelf)
    visit = TownVisit(policy, raw, pages=BOARDS["pages"], shelf=shelf,
                      home_answer=BOARDS["knowledge"], driver=driver,
                      scratch=Path(policy._overweight_surplus_record_path).parent, sale_price=price)
    with patch if patch is not None else contextlib.nullcontext():
        left = _run(policy, visit, stop)
    return policy, visit, left, driver, holder, price


class HomeSupplyCap1207RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        policy, cls.first, cls.first_left, driver, cls.holder, price = first_visit()
        cls.policy1 = policy
        cls.first_reasons = [reason for _key, reason in cls.first.rows]
        cls.first_tidy = home_cap._state(policy)["ended"] == policy._town_visit_epoch
        # The next arrival (DECLARED CONSTRUCTED, module docstring).
        turn = cls.first.raw["turn"] + LATER
        dungeon = copy.deepcopy(BOARDS["dungeon"])
        dungeon["turn"] = turn - 50
        snapshot = policy.with_known_skill_exp(parse_snapshot(dungeon, policy._monrace_knowledge))
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, snapshot, policy.choose_key(snapshot))
        post(policy, key)
        cls.raw2 = copy.deepcopy(cls.first.raw)
        cls.raw2["turn"] = turn
        cls.raw2["store"] = None
        cls.raw2["player"]["recalling"] = False
        start = BOARDS["overweight"]["player"]
        cls.raw2["player"]["y"], cls.raw2["player"]["x"] = start["y"], start["x"]
        pages = {str(store): page for store, page in cls.first.pages.items() if store != 7}
        cls.second = TownVisit(policy, cls.raw2, pages=pages, shelf=copy.deepcopy(cls.first.shelf),
                               home_answer=BOARDS["knowledge"], driver=driver,
                               scratch=Path(policy._overweight_surplus_record_path).parent,
                               sale_price=price)
        cls.second_left = _run(policy, cls.second)
        cls.policy2 = policy

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    @staticmethod
    def reverted(patch=None, shelf_edit=None, stop=None):
        """The first visit under ``patch``: (policy, visit)."""
        policy, visit, _left, _driver, holder, _price = first_visit(patch, shelf_edit, stop)
        holder.cleanup()
        return policy, visit

    def setUp(self):
        self.policy, _driver, holder = restored()
        self.addCleanup(holder.cleanup)
        self.arrival = board(self.policy, "overweight")
        self.items = self.policy._home_knowledge_items

    def row(self, test):
        return next(item for item in self.items if test(item))

    def census(self, rows):
        self.policy._home_knowledge_items = tuple(rows)

    # --- the recorded Home --------------------------------------------------------------------

    def test_the_keep_amounts_of_the_recorded_home(self):
        policy, arrival = self.policy, self.arrival
        rows = [item for item in self.items if speed(item)]
        self.assertEqual((len(rows), sum(item.count for item in rows)), (19, 1832))
        self.assertEqual(home_supply_cap.carry_target(policy, arrival, rows[0]), 10)

        def keep(tval, sval):
            row = self.row(lambda item: (item.tval, item.sval) == (tval, sval))
            return home_supply_cap.keep_amount(policy, arrival, row)
        # Consumables: one stack (99 > 3 x the carry target).
        self.assertEqual((keep(*SPEED), keep(75, 60), keep(75, 37)), (99, 99, 99))
        # The own realm books (仙術, 91) and the carried Rod of Recall: 2 spares.
        self.assertEqual((keep(91, 0), keep(91, 1), keep(91, 2), keep(TVAL_ROD, 3)), (2, 2, 2, 2))
        # Held supplies (item_fate ``held``) have no keep: the Potions of Enlightenment.
        self.assertIsNone(keep(75, 56))

    def test_the_surplus_rows_of_the_recorded_home(self):
        policy, arrival = self.policy, self.arrival
        self.assertTrue(home_supply_cap.window_open(policy, arrival))
        self.assertTrue(home_supply_cap.begins_with(policy, arrival))
        rows = home_supply_cap.surplus_rows(policy, arrival)
        # Only the Speed rows free whole rows: ten uninscribed rows of 99.  The 9 rows inscribed
        # {@2} like the carried 10 stay (``_carried_name``), the Healing and the Resistance rows
        # the pack would keep in part stay (``_pack_wants``), a book or a rod of one row frees none.
        self.assertEqual(list(rows), [SPEED])
        self.assertEqual([(item.count, item.inscription) for item in rows[SPEED]], [(99, "")] * 10)
        self.assertEqual(home_cap.shed_count(policy, arrival), 2 + 10)
        self.assertTrue(all(home_cap.sheds(policy, arrival, item) for item in rows[SPEED]))
        # The relief's pile guard: a row of 99 joins no carried stack (99 + 10 > 99).
        probe = replace(rows[SPEED][0], slot="home-surplus")
        self.assertFalse(policy._home_full_merge_reserved(arrival, probe, destroy=False))

    # --- the two visits -----------------------------------------------------------------------

    def test_the_visit_sheds_the_speed_surplus(self):
        visit = self.first
        self.assertTrue(self.first_left, visit.rows[-6:])
        self.assertFalse([reason for reason in self.first_reasons
                          if any(word in (reason or "") for word in STOPPING)])
        self.assertEqual(visit.refusals, [])
        # The full-Home relief sells three rows of 99 (they pile onto no carried stack: the pile
        # guard), the freed rows take the visit's deposits, then the cap tidy (the Home at 240,
        # supply set) sells seven: the ten uninscribed rows of 99.
        self.assertEqual(len(_sold(visit, "スピードの薬")), 10)
        self.assertTrue(self.first_tidy)
        supply_takes = [take for take in visit.tidy_takes if take[1] == 99]
        self.assertEqual(len(supply_takes), 7)
        self.assertTrue(all(name.startswith("スピードの薬") for name, _count in supply_takes))
        self.assertEqual(len(visit.shelf), 232)
        sold = {event[2].split(" ")[0] for event in visit.events if event[0] == "sell"}
        self.assertEqual(sold, {"スピードの薬", "ウルクのスプリント・メイル", "器用さの指輪",
                                "知能のアミュレット"})
        self.assertEqual(visit.raw["player"]["gold"] - BOARDS["overweight"]["player"]["gold"],
                         94550)
        # The {@2} rows like the carried 10 and the kind's keep stay: 842 potions in 9 rows.
        left = [entry for entry in visit.shelf if (entry["tval"], entry["sval"]) == SPEED]
        self.assertEqual(sum(entry["count"] for entry in left), 1832 - 10 * 99)
        self.assertEqual({entry.get("inscription") for entry in left}, {"@2"})
        # No row of the kind went back to the Home: no oscillation.
        self.assertFalse([event for event in visit.events
                          if event[0] == "deposit" and event[1].startswith("スピードの薬")])

    def test_the_next_visit_restocks_nothing_it_shed(self):
        visit, policy = self.second, self.policy2
        self.assertTrue(self.second_left, visit.rows[-6:])
        self.assertFalse([reason for _key, reason in visit.rows
                          if any(word in (reason or "") for word in STOPPING)])
        self.assertEqual(visit.refusals, [])
        # No Speed potion is bought, deposited, taken or sold in the next visit ...
        self.assertFalse([event for event in visit.events if "スピードの薬" in str(event)])
        # ... and the Black Market's optional potions buy none: the Home holds more than one
        # carry target (optional_stock ``purchase_allowance``).
        last = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(visit.raw),
                                                          policy._monrace_knowledge))
        ware = replace(self.row(speed), slot="bm")
        self.assertEqual(optional_stock.purchase_allowance(policy, last, ware), 0)
        # The supply tidy finds no row past the keep it can sell (the {@2} rows: open point).
        self.assertFalse(home_supply_cap.begins_with(policy, last))

    # --- the window ---------------------------------------------------------------------------

    def test_a_home_below_the_threshold_is_untouched(self):
        policy, arrival = self.policy, self.arrival
        artifacts = [item for item in self.items if item.is_artifact]
        drop = {id(item) for item in artifacts[:240 - (home_cap.HOME_CAPACITY - 11)]}
        self.census(item for item in self.items if id(item) not in drop)
        self.assertEqual(home_cap.stock_count(policy, arrival), 229)
        self.assertFalse(home_supply_cap.window_open(policy, arrival))
        self.assertFalse(home_supply_cap.begins_with(policy, arrival))
        self.assertFalse(any(home_cap.sheds(policy, arrival, item)
                             for item in policy._home_knowledge_items if speed(item)))
        self.assertEqual(home_cap.shed_count(policy, arrival), 2)

    def test_the_window_closes_under_its_floor(self):
        policy, arrival = self.policy, self.arrival
        others = [item for item in self.items if not speed(item)]
        rows = [item for item in self.items if speed(item)]

        def at(count, supply):
            self.census([*others[:count - len(rows)], *rows])
            policy._home_full_relief = HomeFullRelief(remaining=count - 200, town=1, cap=True,
                                                      supply=supply)
            return home_supply_cap.window_open(policy, arrival)
        self.assertTrue(at(230, False))
        self.assertFalse(at(225, False))   # Not begun under capacity - 10 ...
        self.assertTrue(at(225, True))     # ... but a begun supply tidy goes on ...
        self.assertTrue(at(220, True))
        self.assertFalse(at(219, True))    # ... until the Home is under capacity - 20.

    # --- the exclusions -----------------------------------------------------------------------

    def assert_never_shed(self, item, why):
        """Three rows of 99 of ``item`` replace three artifacts: none is surplus, and none is
        shed by the cap (the Speed surplus still is)."""
        policy, arrival = self.policy, self.arrival
        drop = {id(entry) for entry in [entry for entry in self.items if entry.is_artifact][:3]}
        added = replace(item, count=99)
        self.census([*(entry for entry in self.items if id(entry) not in drop),
                     *(added for _ in range(3))])
        self.assertTrue(home_supply_cap.excluded(policy, arrival, item), why)
        self.assertIsNone(home_supply_cap.keep_amount(policy, arrival, item), why)
        found = home_supply_cap.surplus_rows(policy, arrival)
        self.assertFalse([row for rows in found.values() for row in rows if row == added], why)
        self.assertFalse(home_supply_cap.sheds(policy, arrival, added), why)
        self.assertTrue(found.get(SPEED), why)

    def test_every_exclusion_holds(self):
        plain = self.row(lambda item: speed(item) and not item.inscription)
        policy, arrival = self.policy, self.arrival
        self.assertFalse(home_supply_cap.excluded(policy, arrival, plain))
        self.assert_never_shed(replace(plain, sval=SV_POTION_RESTORE_MANA, name="魔力復活の薬"),
                               "Restore Mana")
        self.assert_never_shed(replace(plain, is_artifact=True), "artifact")
        self.assert_never_shed(replace(plain, known=False), "unidentified")
        self.assert_never_shed(replace(plain, aware=False), "unaware")
        for inscription in ("!s", "!d", "!*"):
            self.assert_never_shed(replace(plain, inscription=inscription,
                                           name=f"スピードの薬 {{{inscription}}}"), inscription)
        self.assert_never_shed(replace(plain, is_bounty=True), "quest-tagged")
        self.assertTrue(kept_staff(arrival, replace(plain, tval=TVAL_STAFF,
                                                    sval=SV_STAFF_DESTRUCTION)))
        self.assert_never_shed(replace(plain, tval=TVAL_STAFF, sval=SV_STAFF_DESTRUCTION,
                                       name="*破壊*の杖"), "never_dispose kept_staff")
        armour = self.row(lambda item: item.is_equipment and not item.is_artifact and item.known)
        self.assertTrue(home_supply_cap.excluded(policy, arrival, armour))
        self.assertIsNone(home_supply_cap.keep_amount(policy, arrival, armour))
        # A plan's reservation (item_reservation, through item_fate ``held``).
        reserved = replace(plain, name="スピードの薬 (reserved)")
        available = item_fate.item_available
        with mock.patch.object(item_fate, "item_available", side_effect=lambda p, s, item, *rest: (
                item.name != reserved.name and available(p, s, item, *rest))):
            self.assert_never_shed(reserved, "reservation")

    def test_books_and_devices(self):
        policy, arrival = self.policy, self.arrival
        book = self.row(lambda item: item.tval == TVAL_REALM_BOOK)
        self.assertEqual(home_supply_cap.keep_amount(policy, arrival, book), 2)
        other = replace(book, tval=TVAL_OTHER_BOOK, name="Lv1 魔術の魔法書", inscription="")
        self.assertIsNone(home_supply_cap.keep_amount(policy, arrival, other))
        rod = self.row(lambda item: item.tval == TVAL_ROD)
        self.assertEqual(home_supply_cap.keep_amount(policy, arrival, rod), 2)
        carried = {(item.tval, item.sval) for item in arrival.inventory}
        uncarried = next(sval for sval in range(40) if (TVAL_ROD, sval) not in carried)
        self.assertIsNone(home_supply_cap.keep_amount(
            policy, arrival, replace(rod, sval=uncarried, name="ロッド", inscription="")))
        # The {@ma!k} book row cannot be tagged for a sale: never a surplus row.
        self.assertFalse(policy._sale_tag_bindable(book))

    # --- revert proofs (each hunk reverted: the visit sheds less) --------------------------

    def test_without_the_supply_sheds_the_tidy_sheds_nothing(self):
        """home_cap ``sheds``: without its supply term the tidy sells no Speed row (the relief's
        three stay sold)."""
        _policy, visit = self.reverted(
            mock.patch.object(home_supply_cap, "sheds", lambda *args: False))
        self.assertEqual(len(_sold(visit, "スピードの薬")), 3)
        self.assertGreater(len(visit.shelf), 232)

    @staticmethod
    def policy_home_sees(**over):
        """policy_home's ``home_supply_cap`` with ``over`` replaced (only policy_home's calls)."""
        names = {name: getattr(home_supply_cap, name) for name in dir(home_supply_cap)
                 if not name.startswith("__")}
        return mock.patch.object(policy_home, "home_supply_cap",
                                 types.SimpleNamespace(**{**names, **over}))

    def test_without_the_pile_guard_no_row_is_sold(self):
        """policy_home ``_home_full_merge_reserved``: a row of 99 counted as piling onto the
        carried {@2} 10 is merge-reserved, and no Speed row is sold."""
        _policy, visit = self.reverted(self.policy_home_sees(past_keep=lambda *args: False))
        self.assertEqual(_sold(visit, "スピードの薬"), [])

    def test_without_the_load_line_the_tidy_takes_none(self):
        """policy_home's cap candidates: a row of 39.6 lb is taken only to the no-slowdown line;
        without it the tidy takes no row (the relief's three stay sold)."""
        _policy, visit = self.reverted(self.policy_home_sees(take_fits=lambda *args: False))
        self.assertEqual(len(_sold(visit, "スピードの薬")), 3)

    def test_without_the_carried_name_exclusion_fewer_rows_go(self):
        """home_supply_cap ``_carried_name``: a {@2} row taken out is not told from the carried
        {@2} 10, and the visit frees fewer rows."""
        _policy, visit = self.reverted(
            mock.patch.object(home_supply_cap, "_carried_name", lambda *args: False))
        self.assertLess(len(_sold(visit, "スピードの薬")), 10)

    def test_the_kind_that_frees_the_most_rows_goes_first(self):
        """home_cap ``one_supply_kind``: DECLARED CONSTRUCTED three rows of 99 Potions of Resist
        Cold (a kind the pack does not carry), last on the shelf, replace three artifacts: the
        full-Home relief sells one of them, and the tidy finds one Resist Cold row past the keep
        against Speed's nine."""
        def edit(shelf):
            row = next(entry for entry in shelf if (entry["tval"], entry["sval"]) == SPEED)
            artifacts = [index for index, entry in enumerate(shelf) if entry.get("is_artifact")][:3]
            shelf = [entry for index, entry in enumerate(shelf) if index not in artifacts]
            for _ in range(3):
                potion = copy.deepcopy(row)
                potion.update(sval=SV_POTION_RESIST_COLD, name="耐冷の薬", inscription="")
                shelf.append(potion)
            return shelf

        def tidy_take(visit):
            """The cap tidy's first take of a supply row (a whole row of 99; the fates' sales,
            the amulet, come first)."""
            return next((name for name, count in visit.tidy_takes if count == 99), None)
        _policy, visit = self.reverted(shelf_edit=edit, stop=tidy_take)
        self.assertTrue((tidy_take(visit) or "").startswith("スピードの薬"), visit.events)
        _policy, visit = self.reverted(
            mock.patch.object(home_cap, "one_supply_kind", lambda _p, _s, planned: planned),
            shelf_edit=edit, stop=tidy_take)
        self.assertTrue((tidy_take(visit) or "").startswith("耐冷の薬"), visit.events)


def setUpModule():
    # The rod keepers the visit was recorded with (module docstring).
    unittest.addModuleCleanup(whole_rod_stacks.patches().close)


if __name__ == "__main__":
    unittest.main()
