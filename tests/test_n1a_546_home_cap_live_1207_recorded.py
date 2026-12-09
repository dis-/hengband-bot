"""n1-a life-546 2026-12-07 23:01 (build bot-19d4e51c3, the supply cap deployed): the town visit
sold no Home row and the Home stayed at 240 of 240 rows (recorded).

The supply cap (home_supply_cap, supervisor 2026-12-07) passed its recorded test
(tests/test_home_supply_cap_1207_recorded.py), whose pack carried its 10 Potions of Speed.  The
live pack carried 7 of them (carry target 10): the retention reserved the 3 short from every
probed Home row, so ``_pack_wants`` barred all 19 rows of Potions of Speed, ``surplus_rows`` was
empty, and neither the full-Home relief nor the cap tidy had a supply row to sell.  The visit's
relief identified a carried ring (protected), the overweight surplus sold the axe, the cap tidy
began and ended with nothing to shed (no reason of it survived the visit's next decisions).

Since 2026-12-07 (home_supply_cap ``shortfall_only`` / ``release``) the pack's shortfall alone
bars no row: the kind's Home keep holds the pack's restock, and the taken row is released from
the shortfall (its retention 0, as for a pack at its target), so it is sold whole.

Recorded: tests/fixtures/n1a-546-home-cap-live-1207 (tests/extract_n1a_546_home_cap_live_1207
_fixture.py): the last dungeon board, the arrival board of decision 879 (turn 15398372: 23 pack
stacks, 208.4 lb, 7 Potions of Speed {@2}), the Home page of decision 880 (240 of 240 rows) and
the visit's decisions 879-900.

DECLARED RECONSTRUCTED: the evidence holds no town-arrival checkpoint and no Home list.  The
policy is the same character's 2026-12-07 arrival of tests/test_n1a_546_homefull_destroy_1207
_recorded.py (``restored``: the 12:34 checkpoint, the 14:38 ``~9`` Home list of 240 rows), driven
through the live last dungeon board.  The Home page of decision 880 shows the same 19 rows of
Potions of Speed as that list (pinned below; a few counts of other kinds differ, e.g. the Potions
of Healing are 99 + 92 there and 99 + 99 + 91 in the list).  The simulated visit
(tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores' observable effects only; a
sale pays ``item_fate.sale_value`` a unit, MP full as in the 546 test) starts from the arrival
board and runs until the cap tidy ends this visit.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import home_cap, home_supply_cap, item_fate
from hengbot.home_full_relief import relief_of
from hengbot.model import SV_POTION_SPEED, TVAL_POTION, parse_snapshot
from hengbot.policy import HengbotPolicy
from support.town_visit_sim import TownVisit, post
from test_n1a_546_homefull_destroy_1207_recorded import BOARDS as HOME_BOARDS, restored

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-cap-live-1207"
BOARDS = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
SPEED = (TVAL_POTION, SV_POTION_SPEED)
LIMIT = 200
# policy_home ``_home_full_parked_sale_key`` (2026-12-09) off: the relief closes as recorded.
PARKED_SALE_OFF = mock.patch.object(HengbotPolicy, "_home_full_parked_sale_key",
                                    lambda self, snapshot: None)


def speed(item):
    return (item["tval"], item["sval"]) == SPEED


def live_policy():
    """(policy, driver, holder): ``restored`` driven through the live last dungeon board."""
    policy, driver, holder = restored()
    dungeon = policy.with_known_skill_exp(
        parse_snapshot(copy.deepcopy(BOARDS["dungeon"]), policy._monrace_knowledge))
    with contextlib.redirect_stdout(io.StringIO()):
        key = driver(policy, dungeon, policy.choose_key(dungeon))
    post(policy, key)
    return policy, driver, holder


def arrival(policy):
    return policy.with_known_skill_exp(
        parse_snapshot(copy.deepcopy(BOARDS["arrival"]), policy._monrace_knowledge))


def visit(patch=None):
    """The visit from the arrival board until the cap tidy ends it (or ``LIMIT``):
    (policy, visit, tidy ended)."""
    policy, driver, holder = live_policy()
    prices = {}
    for item in policy._home_knowledge_items:
        prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))

    def price(item):  # DECLARED CONSTRUCTED (module docstring)
        return prices.get((item["tval"], item["sval"]), 0)
    raw = copy.deepcopy(BOARDS["arrival"])
    raw["player"]["mp"] = raw["player"]["max_mp"]
    town = TownVisit(policy, raw, pages=HOME_BOARDS["pages"],
                     shelf=copy.deepcopy(HOME_BOARDS["knowledge"]["knowledge"]["items"]),
                     home_answer=HOME_BOARDS["knowledge"], driver=driver,
                     scratch=Path(policy._overweight_surplus_record_path).parent, sale_price=price)
    town.holder = holder
    ended = False
    with patch if patch is not None else contextlib.nullcontext():
        for _ in range(LIMIT):
            _board, key = town.decide()
            if home_cap._state(policy)["ended"] == policy._town_visit_epoch:
                ended = True
                break
            if not key:
                continue
            following = town.reply(key)
            post(policy, key)
            town.raw = following
            if key.startswith("~9"):
                town.consume_home_answer()
    return policy, town, ended


def sold_speed(town):
    return [event[3] for event in town.events if event[0] == "sell" and event[2].startswith("スピードの薬")]


class HomeCapLive546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.town, cls.ended = visit()
        cls.town.holder.cleanup()

    def test_the_recording(self):
        """The live visit: the relief's protected ring, the axe's overweight sale, no Home row sold;
        the arrival pack 7 Potions of Speed of a carry target of 10; the Home page as the list."""
        reasons = [reason for _turn, _key, reason in BOARDS["decisions"]]
        self.assertEqual(reasons[:7], [
            "shop:approach", "home:full-leave-with-surplus", "identify:full",
            "town:entrance-step-off:home:full-skip:identified-item-protected", "shop:travel",
            "shop:in-store-inscribe", "town:overweight-surplus-sold:home-full"])
        self.assertFalse(any(reason.startswith("home:cap") for reason in reasons))
        raw = BOARDS["arrival"]
        self.assertEqual(len(raw["inventory"]), 23)
        self.assertEqual([(item["count"], item["name"]) for item in raw["inventory"] if speed(item)],
                         [(7, "スピードの薬 {@2}")])
        page = BOARDS["home_page"]["store"]
        self.assertEqual((page["stock_num"], page["capacity"]), (240, 240))
        listed = HOME_BOARDS["knowledge"]["knowledge"]["items"]
        rows = [(item["name"], item["count"]) for item in page["items"] if speed(item)]
        self.assertEqual(rows, [(item["name"], item["count"]) for item in listed if speed(item)])
        self.assertEqual(sum(count for _name, count in rows), 1832)
        self.assertEqual(Counter(name for name, _count in rows),
                         {"スピードの薬 {@2}": 9, "スピードの薬 {75%引き}": 9, "スピードの薬 {50%引き}": 1})

    def test_the_shortfall_bars_no_row(self):
        """The pack is 3 short of its 10; the 10 uninscribed rows are past the keep of 99 all the
        same (main: none, every row ``_pack_wants``)."""
        policy, _driver, holder = live_policy()
        self.addCleanup(holder.cleanup)
        board = arrival(policy)
        rows = [row for row in policy._home_knowledge_items if (row.tval, row.sval) == SPEED]
        self.assertEqual(home_supply_cap.carry_target(policy, board, rows[0]), 10)
        self.assertEqual(home_supply_cap.keep_amount(policy, board, rows[0]), 99)
        probe_row = replace(rows[0], slot="home-surplus")
        probe = replace(board, inventory=(*board.inventory, probe_row))
        self.assertEqual(policy._retention_reservation(probe, probe_row), 3)
        self.assertTrue(home_supply_cap.shortfall_only(policy, probe, probe_row))
        surplus = home_supply_cap.surplus_rows(policy, board)
        self.assertEqual(list(surplus), [SPEED])
        self.assertEqual(Counter(policy._item_signature(row)[0] for row in surplus[SPEED]),
                         {"スピードの薬 {75%引き}": 9, "スピードの薬 {50%引き}": 1})
        self.assertTrue(home_supply_cap.begins_with(policy, board))

    def test_the_visit_sells_ten_rows(self):
        """The live path first (the ring identified and kept, the axe sold), then the cap tidy
        sells the 10 rows whole: 240 -> 230 rows, the {@2} rows and the carried 7 untouched."""
        self.assertTrue(self.ended)
        reasons = [reason for _key, reason in self.town.rows]
        self.assertEqual(reasons[:4], [
            "shop:travel", "home:full-leave-with-surplus", "identify:full",
            "town:entrance-step-off:home:full-skip:identified-item-protected"])
        # The axe is sold.  Since 2026-12-09 the full pack's parked room-sale pieces (two rings,
        # an amulet, a shield) are sold first where the relief found no ware
        # (policy_home ``_home_full_parked_sale_key``, n1-a life-546 pack-full churn), and the
        # axe goes as a relief ware rather than town:overweight-surplus-sold:home-full.
        sold = [(event[1], event[2].split(" ")[0]) for event in self.town.events
                if event[0] == "sell"]
        self.assertIn((2, "ドラゴンスレイヤーのロッホアーバー・アックス"), sold)
        self.assertIn((5, "耐久力の指輪"), sold)
        self.assertEqual(sold_speed(self.town), [99] * 10)
        self.assertEqual(len(self.town.shelf), 230)
        self.assertEqual(Counter((item["name"], item["count"]) for item in self.town.shelf if speed(item)),
                         {("スピードの薬 {@2}", 99): 8, ("スピードの薬 {@2}", 50): 1})
        self.assertEqual([(item["count"], item["name"]) for item in self.town.raw["inventory"] if speed(item)],
                         [(7, "スピードの薬 {@2}")])
        self.assertFalse(self.town.refusals)

    def test_revert_the_shortfall_rule(self):
        """Revert proof: with the shortfall barring the rows again the tidy ends with no row sold."""
        # The parked sale of 2026-12-09 is kept off: these proofs read the full pack as recorded.
        with PARKED_SALE_OFF:
            _policy, town, ended = visit(mock.patch.object(home_supply_cap, "shortfall_only",
                                                           lambda *_: False))
        town.holder.cleanup()
        self.assertTrue(ended)
        self.assertEqual(sold_speed(town), [])
        self.assertEqual(len(town.shelf), 240)

    def test_revert_the_release(self):
        """Revert proof: without the release the taken row is reserved for the 3 short, its sale
        is skipped (``sale-item-now-reserved``) and the 99 potions stay carried."""
        # The parked sale of 2026-12-09 is kept off: these proofs read the full pack as recorded.
        with PARKED_SALE_OFF:
            _policy, town, ended = visit(mock.patch.object(home_supply_cap, "released",
                                                           lambda *_: False))
        town.holder.cleanup()
        self.assertTrue(ended)
        self.assertIn("town:entrance-step-off:home:full-skip:sale-item-now-reserved",
                      [reason for _key, reason in town.rows])
        self.assertEqual(sold_speed(town), [])
        self.assertIn((99, "スピードの薬 {75%引き}"),
                      [(item["count"], item["name"]) for item in town.raw["inventory"] if speed(item)])


if __name__ == "__main__":
    unittest.main()
