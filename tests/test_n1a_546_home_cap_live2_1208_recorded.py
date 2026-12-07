"""n1-a life-546 2026-12-08 02:10 (build bot-cf1e6a8e6, the supply cap's release deployed): a
town visit on a Home of 238-239 rows left for the dungeon without one Home row shed (recorded).

The records (tests/fixtures/n1a-546-home-cap-live2-1208, decisions only: the state rows had
rotated): the Home list showed 239 rows, then 238.  On the Home page the cap tidy skipped the
take it had filed (home:full-skip:surplus-target-unobserved: the 小さな鉄の箱 was in neither the
list nor the page), asked a list (238 rows), chose its next ware (a shield, a sale fate, shed
before the supply rows) and left Home for the entrance's take (home:cap-tidy-withdraw,
_home_full_refile_take_key).  The take never came: the departure's purchases (food,
Teleportation, Word of Recall) went first, a Home-first take of a ration replaced the shield's
(home-visit:legacy-withdrawal:superseded-before-operation), no tidy key followed, a weight deposit
made 239 rows and the visit left for the Black Market tour and the dungeon.

The window of the supply shed is 230 rows and up (home_supply_cap ``BEGIN_MARGIN``), not a full
Home only.  What closed the tidy is not in the records (an end's reason is overwritten by the same
decision's next producer).  Two things held an ended tidy shut on every later board of the
visit: the end's latch (``home_cap`` ``STATE["ended"]``: no second begin in the visit) and the
ended tidy's own take, filed and never posted, which ``end`` left active (``finish`` settles only
a done or failed take), so ``begin`` refused on ``_home_errand.active`` and the take was left to
the visit's other owners (home:leave-for-pending-withdraw).  Since 2026-12-08 ``end`` withdraws
that take and an ended tidy of a nearly full Home with rows to shed begins again (``_reopens``,
at most ``REOPEN_LIMIT`` times a visit), its census asked as before (``census_wanted``).

DECLARED CONSTRUCTED: the policy and the boards are the 2026-12-07 23:01 visit's of
tests/test_n1a_546_home_cap_live_1207_recorded.py (``live_policy``, its arrival board, the 14:38
Home list), the town simulated by tests/support/town_visit_sim.py (a sale pays
``item_fate.sale_value``).  The arrival pack leaves out the rings, the amulet, the shield and the
axe that visit deposits or sells, and the Home list leaves out one or two shield rows, so the Home
holds 239 or 238 rows through the visit, as on 2026-12-08.  The tidy's end the records do not show
is the end of a tidy whose take is filed and not taken (``home_cap.end`` on the first board with
one, as the route's end home:cap-tidy-store-unreachable does).  The visit runs to its departure
(fixedquest:prepare-return or the recall).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import json
import lzma
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from hengbot import home_cap, item_fate
from hengbot.home_full_relief import relief_of
from support.town_visit_sim import TownVisit, post
from test_n1a_546_home_cap_live_1207_recorded import BOARDS, live_policy, speed
from test_n1a_546_homefull_destroy_1207_recorded import BOARDS as HOME_BOARDS

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-cap-live2-1208"
RECORDS = json.loads(lzma.decompress((FIXTURE / "decisions.json.xz").read_bytes()))
LIMIT = 300
LETTERS = "abcdefghijklmnopqrstuvw"
# The pieces the 2026-12-07 visit deposits or sells: rings, amulet, shield, polearm.
DEPOSITED_TVALS = frozenset({45, 40, 34, 22})


def departed(policy, town):
    return (town.raw["player"]["recalling"]
            or policy.last_reason.startswith("fixedquest:prepare-return"))


def visit(home_rows, patch=None):
    """The visit to its departure: (town, the shelf when the tidy ended, departed)."""
    policy, driver, holder = live_policy()
    prices = {}
    for item in policy._home_knowledge_items:
        prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))

    def price(item):  # DECLARED CONSTRUCTED (module docstring)
        return prices.get((item["tval"], item["sval"]), 0)
    raw = copy.deepcopy(BOARDS["arrival"])
    raw["player"]["mp"] = raw["player"]["max_mp"]
    raw["inventory"] = [item for item in raw["inventory"] if item["tval"] not in DEPOSITED_TVALS]
    for letter, item in zip(LETTERS, raw["inventory"]):
        item["slot"] = letter
    shelf = copy.deepcopy(HOME_BOARDS["knowledge"]["knowledge"]["items"])
    shields = [index for index, item in enumerate(shelf) if item["tval"] == 34]
    dropped = set(shields[:len(shelf) - home_rows])
    shelf = [item for index, item in enumerate(shelf) if index not in dropped]
    town = TownVisit(policy, raw, pages=HOME_BOARDS["pages"], shelf=shelf,
                     home_answer=HOME_BOARDS["knowledge"], driver=driver,
                     scratch=Path(policy._overweight_surplus_record_path).parent, sale_price=price)
    town.holder = holder
    ended_at = None
    with patch if patch is not None else contextlib.nullcontext():
        for _ in range(LIMIT):
            _board, key = town.decide()
            relief = relief_of(policy)
            if (ended_at is None and relief is not None and relief.cap
                    and relief.sale is not None and not relief.withdrawn):
                home_cap.end(policy)  # DECLARED CONSTRUCTED (module docstring)
                ended_at = len(town.shelf)
            if departed(policy, town):
                break
            if not key:
                continue
            following = town.reply(key)
            post(policy, key)
            town.raw = following
            if key.startswith("~9"):
                town.consume_home_answer()
    holder.cleanup()
    return town, ended_at, departed(policy, town)


def sold_speed(town):
    return [event[3] for event in town.events
            if event[0] == "sell" and event[2].startswith("スピードの薬")]


class HomeCapLive2Recorded546Test(unittest.TestCase):
    def test_the_recording(self):
        """238-239 rows, the tidy's take left Home and never came, no row shed, the visit left."""
        reasons = [row["reason"] for row in RECORDS]
        self.assertEqual(reasons[1:7], [
            "home:full-skip:surplus-target-unobserved",
            "home-errand:request-knowledge:full-home-sale", "policy:none-store-exit",
            "town:entrance-step-off:home:atomic-withdraw-target-unobserved",
            "town:entrance-step-off:home:atomic-withdraw-target-unobserved",
            "home:cap-tidy-withdraw"])
        self.assertEqual(RECORDS[6]["key"], "\x1b")
        self.assertEqual(RECORDS[7]["reason"], "shop:travel")
        self.assertEqual(RECORDS[7]["departure_failed"],
                         ["recall_departure_ready", "food_ready", "teleport_ready"])
        self.assertEqual(RECORDS[16]["home_visit_report"],
                         "home-visit:legacy-withdrawal:superseded-before-operation")
        self.assertEqual(RECORDS[16]["key"], "5pe1\r\x1b")
        self.assertEqual(RECORDS[24]["reason"], "home:weight-overload-deposit")
        self.assertEqual([row["reason"] for row in RECORDS[-2:]],
                         ["town:character-dump", "town:cross-town-bm-tour:travel-1"])
        rows = [row["home_rows"] for row in RECORDS if row["home_rows"] is not None]
        self.assertEqual((rows[0], min(rows), rows[-1]), (239, 238, 239))
        self.assertFalse(any(reason.startswith(("home:cap-tidy-sell", "home:cap-tidy-batch",
                                                "home:cap-tidy-done", "shop:in-store-sell"))
                             for reason in reasons))

    def test_the_ended_tidy_runs_before_the_departure(self):
        """238 and 239 rows: the ended tidy begins again and sells the 10 uninscribed rows of
        Potions of Speed before the departure (238 -> 228, 239 -> 229)."""
        for rows in (238, 239):
            with self.subTest(rows=rows):
                town, ended_at, left = visit(rows)
                self.assertEqual(ended_at, rows)
                self.assertTrue(left)
                self.assertEqual(sold_speed(town), [99] * 10)
                self.assertEqual(len(town.shelf), rows - 10)
                self.assertEqual(Counter(item["name"] for item in town.shelf if speed(item)),
                                 {"スピードの薬 {@2}": 9})
                self.assertFalse(town.refusals)

    def test_revert_the_reopen(self):
        """Revert proof: with the end's latch for the whole visit the visit leaves at 238 rows."""
        town, ended_at, left = visit(238, mock.patch.object(home_cap, "_may_reopen", lambda *_: False))
        self.assertEqual(ended_at, 238)
        self.assertTrue(left)
        self.assertEqual(sold_speed(town), [])
        self.assertEqual(len(town.shelf), 238)

    def test_revert_the_withdrawn_take(self):
        """Revert proof: an ended tidy's filed take left active holds every begin; the take is
        left to the visit (home:leave-for-pending-withdraw) and the visit leaves at 238 rows."""
        town, ended_at, left = visit(238, mock.patch.object(
            home_cap, "_withdraw_take", lambda policy: policy._home_errand.finish()))
        self.assertEqual(ended_at, 238)
        self.assertTrue(left)
        self.assertIn("home:leave-for-pending-withdraw", [reason for _key, reason in town.rows])
        self.assertEqual(sold_speed(town), [])
        self.assertEqual(len(town.shelf), 238)


if __name__ == "__main__":
    unittest.main()
