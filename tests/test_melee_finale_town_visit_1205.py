"""n1-a's next town visit, driven to its departure (supervisor 2026-12-05, melee S3 before
landing).

The melee finale's town work (stage S3: the purchases toward the table's counts, the preparation
phase's tidy step) must leave the visit's own work as it was: the visit departs within its stage
limits, with no designed halt or stop and no stage deadline, no purchase refused twice, and the
weight answer kept (overweight_departure: within the tolerated weight).

Recorded: n1-a life-546, tests/fixtures/n1a-546-melee-finale-1205 (the town-arrival checkpoint at
game turn 12767104 in Angwil, 23 of 23 pack stacks, 240 of 240 Home stacks): its first three
journal rows are replayed as recorded, the fourth board (the Home list just answered) starts the
simulated visit.  The store pages are the ones the same arrival recorded
(``pages.json.xz``, tests/extract_n1a_546_melee_finale_visit_1205_fixture.py).

DECLARED CONSTRUCTED: every answer after the start (tests/support/town_visit_sim.py: the store's
observable effects; no town monster; the turn advance not modelled; a sale pays
``item_fate.sale_value`` a unit since 2026-12-07 23:01, so the sell stage's deadline sees the gold
of the supply tidy's eleven sales), and for the
played visit ``ACTIVE_STYLES`` patched to play ``MELEE`` with the Angband recall depth 95 (the
activation is a later step of the supervisor's).

The not-played visit is the one n1-a makes next.  Its decisions are pinned to the ones the main
line before stage S3 takes on the same simulated visit (``MAIN_DECISIONS``: main 52e533c218 run on
this module's visit, 2026-12-05): the melee finale's purchases are held (melee_finale ``held``),
the Temple's one Heroism potion is the ordinary carry's, and the fixed-quest step is the same.
(An earlier run of the main copy went to ``fixedquest:prepare-return`` at step 13: that copy
lacked strategy/quests/quest-value.jsonc; with the file both lines read the recall.)
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import finale_prep, finale_style, item_fate, melee_finale, overweight_departure
from hengbot.model import parse_snapshot
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
START = 3
LIMIT = 300
PLAYED = frozenset({finale_style.DEVICE, finale_style.MELEE})
# Reasons a visit must not show: a designed halt or stop, a stage deadline, a blocked departure.
STOPPING = ("halt", "stage-deadline", "town:blocked", "town:stop", "deadline")

# The main line's decisions on the same visit (key, reason).
MAIN_DECISIONS = [
    ("5 pj2\r\x1b", "home-errand:atomic-withdraw:full-home-sale"),
    ("\x1b`n&.", "shop:travel"),
    ("{v@0\r", "shop:in-store-inscribe"),
    ("d02\ry", "shop:in-store-sell"),
    ("\x1b", "home:scan-leave-store"),
    ("~9\x1b", "home:request-knowledge-scan"),
    ("\x1b`n(.", "shop:travel"),
    ("du\x1b", "home:weight-overload-deposit"),
    ("5", "equipment-transaction:travel-home:await-entry"),
    ("~9\x1b", "equipment-transaction:catalogue-request-knowledge"),
    ("\x1b", "equipment-transaction:home-catalog-acquired"),
    ("5", "policy:none-wait"),
    ("\x1b", "home:full-queue-surplus-withdraw"),
    ("\x1b`n!.", "shop:travel"),
    ("\x1b", "town-progress-invariant:continue-observed-shop"),
    ("7", "shop:approach"),
    ("\x1b`n!.", "shop:travel"),
    ("pc1\r\r", "shop:in-store-buy"),
    ("\x1b", "shop:in-store-done"),
    ("\x1b`n(.", "shop:travel"),
    ("\x1b", "home:leave-for-pending-withdraw"),
    ("5pe1\r\x1b", "home:atomic-withdraw"),
    ("~9\x1b", "home:request-knowledge-scan"),
    ("9", "town:entrance-step-off:home:process-next-batch-item"),
    ("1", "shop:approach"),
    ("\x1b", "home:route-claim-unfulfilled"),
    ("6", "town:entrance-step-off:shop:observed-operation-uncomposable"),
    ("\x1b`n%.", "shop:travel"),
    ("pi1\r\r", "shop:in-store-buy"),
    ("\x1b", "shop:in-store-done"),
    ("\x1b`n'.", "shop:travel"),
    ("\x1b", "shop:observe-and-leave"),
    ("\x1b`n$.", "shop:travel"),
    ("pe1\r\r", "shop:in-store-buy"),
    ("\x1b", "shop:in-store-done"),
    ("\x1b`n#.", "shop:travel"),
    ("\x1b", "shop:observe-and-leave"),
    ("7", "town:entrance-step-off:town:end-step-off"),
    ("\x1b`n(.", "shop:travel"),
    ("\x1b", "home:route-claim-unfulfilled"),
    ("3", "town:entrance-step-off:town:end-step-off"),
    ("7", "shop:approach"),
    ("\x1b", "home:route-claim-unfulfilled"),
    ("9", "town:entrance-step-off:town:end-step-off"),
    ("rka", "town:repetition-depart:recall"),
    ("R&\r", "town:wait-recall"),
]

# The Home-space fix (melee-home-space-1205) on the same visit: what differs from MAIN_DECISIONS.
# 1. The arrival's full-Home relief sells the 29 丸い小石 (1d2) at the Weaponsmith instead of the
#    two 鑑定の杖 at the Alchemist: the pebbles fire from no launcher the character wears (a heavy
#    crossbow) and no longer wait for an identification no one asks (item_fate
#    ``identification_settles``), so the relief order reaches them first.
FIRST_RELIEF = [
    ("5    pF29\r\x1b", "home-errand:atomic-withdraw:full-home-sale"),
    ("\x1b`n#.", "shop:travel"),
    ("{v@0\r", "shop:in-store-inscribe"),
    ("d029\ry", "shop:in-store-sell"),
]
# 2. Main's ``home:route-claim-unfulfilled`` (step 25) is the cap tidy: the Home's ten arrow and
#    bolt stacks for no worn launcher, each taken and sold at the Weaponsmith (the Home 240 -> 230
#    stacks; main kept all 240: the tidy began on a settled Home and its second walk to the
#    Weaponsmith was refused by the shelf evidence).
CAP_TIDY_SALES = [("D", 20), ("C", 25), ("B", 22), ("A", 20), ("z", 21), ("y", 19), ("x", 28),
                  ("w", 11), ("v", 6), ("u", 18)]
CAP_TIDY_WARES = ["アニマルキラーの細矢 (1d3) (+7,+2)", "束矢 (2d4) {上質}", "束矢 (2d4) {上質}",
                  "束矢 (2d4) {上質}", "矢 (1d4)", "矢 (1d4)", "殺戮の矢 (2d4) (+9,+9)",
                  "冷気の矢 (1d4) (+6,+10)", "殺傷の矢 (1d4) (+7,+7)",
                  "アニマルキラーの矢 (1d4) (+5,+6)"]
CAP_TIDY = [step for slot, count in CAP_TIDY_SALES for step in (
    ("\x1b", "home:cap-tidy-withdraw"),
    (f"5    p{slot}{count}\r\x1b", "home-errand:atomic-withdraw:full-home-sale"),
    ("\x1b`n#.", "shop:approach"),
    ("{u@0\r", "shop:in-store-inscribe"),
    (f"d0{count}\ry", "shop:in-store-sell"),
    ("\x1b", "home:scan-leave-store"),
    ("~9\x1b", "home:request-knowledge-scan"),
    ("\x1b`n(.", "shop:travel"),
)][:-1]
# 3. After the tidy the Home is no longer settled, so the catalogue's owed Speed potion is taken
#    (main's claim stayed unfulfilled), and main's later fruitless Home walks (steps 35-36 and
#    38-43: route-claim-unfulfilled twice, the Weaponsmith look) are not made.
# 4. The supply cap (supervisor 2026-12-07, home_supply_cap): the Home still holds 230 of 240
#    stacks, so the tidy also sells the supply rows past their kind's keep, the kinds that free
#    the most rows first: ten rows of 99 Potions of Speed {50%引き} at the Alchemist (the pack
#    carries 9 of its 10 under another discount; since the live fix of 2026-12-07 23:01 that
#    shortfall bars no row, home_supply_cap ``release``), then the one Staff of Identify (21
#    charges) past the kind's keep of two spares (the pack carries the kind) at the Magic shop
#    (the Home 230 -> 219, under the floor of 220).
SPEED_SLOTS = "ponmlkjihg"
SUPPLY_TIDY = [step for slot, store, take, sale in (
    *((slot, "%", f"5p{slot}99\r\x1b", "d099\ry") for slot in SPEED_SLOTS),
    ("Y", "&", "5pY\x1b", "d0y")) for step in (
    ("\x1b`n(.", "shop:travel"),
    ("\x1b", "home:cap-tidy-withdraw"),
    (take, "home-errand:atomic-withdraw:full-home-sale"),
    (f"\x1b`n{store}.", "shop:approach"),
    ("{u@0\r", "shop:in-store-inscribe"),
    (sale, "shop:in-store-sell"),
    ("\x1b", "home:scan-leave-store"),
    ("~9\x1b", "home:request-knowledge-scan"),
)]
SUPPLY_TIDY_WARES = [*["スピードの薬 {50%引き}"] * len(SPEED_SLOTS), "鑑定の杖 (21回分)"]
# 5. The catalogue's owed Speed potion is taken; the walk to the Alchemist for the Teleportation
#    scroll starts from the Home's entrance (one decision, as main's step-off and travel).
CATALOGUE_TAKE = [
    ("\x1b`n(.", "shop:travel"),
    ("\x1b", "home:queue-catalogue-shortage"),
    ("5pn1\r\x1b", "home:atomic-withdraw"),
    ("\x1b`n%.", "town-progress-invariant:defect:shop:observed-operation-uncomposable"
                 "=>town-progress-invariant:approach"),
]
NEXT_DECISIONS = [*FIRST_RELIEF, *MAIN_DECISIONS[4:25], *CAP_TIDY, *SUPPLY_TIDY, *CATALOGUE_TAKE,
                  *MAIN_DECISIONS[28:35], MAIN_DECISIONS[37], *MAIN_DECISIONS[44:]]


def simulate(*, played=False):
    """(policy, visit, departed): the recorded rows 0-2 replayed, then the simulated visit."""
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        driver = cli_driver(scratch)
        policy, journal, steps = load(FIXTURE, scratch, driver=driver)
        for row, supply in steps[:START]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            assert (key, policy.last_reason) == (row["key"], row["reason"]), row
            post(policy, row["key"])
        steps[START][1]()
        raw = json.loads(journal[START]["line"])
        answer = next(json.loads(line) for line in journal[START]["inputs"]
                      if json.loads(line).get("type") == "knowledge")
        pages = json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))

        def price(item):  # DECLARED CONSTRUCTED: the bot's own known value of the kind a unit
            return prices.get((item["tval"], item["sval"]), 0)
        visit = TownVisit(policy, raw, pages=pages, shelf=answer["knowledge"]["items"],
                          home_answer=answer, driver=driver, scratch=scratch, sale_price=price)
        with contextlib.ExitStack() as stack:
            if played:
                stack.enter_context(mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED))
                visit.raw["progress"]["dungeon_recall_depths"]["1"] = 95
                visit.raw["progress"]["recall_depth"] = 95
            departed = visit.run(LIMIT)
            board = policy.with_known_skill_exp(
                parse_snapshot(visit.raw, policy._monrace_knowledge))
            report = melee_finale.readiness(policy, board)
        return policy, visit, departed, board, report


class TownVisitTest(unittest.TestCase):
    def assert_visit_answers(self, policy, visit, departed, board):
        reasons = [reason for _key, reason in visit.rows]
        self.assertTrue(departed, reasons[-5:])
        self.assertEqual(reasons[-2:], ["town:repetition-depart:recall", "town:wait-recall"])
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)])
        # No purchase or take refused twice (the same refusal twice is a loop).
        self.assertFalse([event for event, count in Counter(map(repr, visit.refusals)).items()
                          if count > 1])
        limit = policy._inventory_weight_limit(board)
        self.assertLessEqual(policy._inventory_weight(board),
                             overweight_departure.tolerated_weight(limit))
        self.assertLessEqual(len(board.inventory), 23)

    def test_the_next_visit(self):
        """Not played (n1-a's next visit): the main line's 46 decisions with the Home-space
        fix's differences (``NEXT_DECISIONS``: a different first relief ware, the cap tidy's ten
        sales and the supply cap's eleven, the owed Speed potion taken, two fruitless walks gone),
        the Temple's Heroism potion the ordinary carry's one; the table's rows owed and held."""
        policy, visit, departed, board, report = simulate()
        self.assert_visit_answers(policy, visit, departed, board)
        self.assertEqual(visit.rows, NEXT_DECISIONS)
        sold = [event[2] for event in visit.events if event[0] == "sell"]
        self.assertEqual(sold, ["丸い小石 (1d2)", *CAP_TIDY_WARES, *SUPPLY_TIDY_WARES])
        self.assertEqual(len(policy._home_knowledge_items), 219)
        self.assertEqual(report["held_purchases"], ["star_healing", "heroism", "teleport"])
        self.assertEqual(finale_prep.phase(policy).step, finale_prep.IDLE)
        self.assertEqual(visit.refusals, [])

    def test_the_played_visit(self):
        """Played: the cap tidy frees 21 Home stacks (240 -> 219) before the phase starts (it
        starts once the owed Teleportation and Heroism are bought); its check step then finds
        the Home able to take them but the pack holding two stacks the descent does not carry
        (the Resistance potion, *Remove Curse*) for six slots, and ends the phase by that name,
        ``check:tidy-pack-short:6``; the visit departs.  The tidy step is not reached: the
        release rule (no spellbook, no magic device) is the coordinator's to widen."""
        policy, visit, departed, board, _report = simulate(played=True)
        self.assert_visit_answers(policy, visit, departed, board)
        self.assertEqual(len(policy._home_knowledge_items), 219)
        sold = [event[2] for event in visit.events if event[0] == "sell"]
        self.assertEqual(sold, ["丸い小石 (1d2)", *CAP_TIDY_WARES, *SUPPLY_TIDY_WARES])
        held = finale_prep.phase(policy)
        self.assertEqual(held.step, finale_prep.STOPPED, held.log)
        self.assertEqual(held.stopped, "check:tidy-pack-short:6")
        self.assertFalse(held.lifted)
        self.assertEqual([step for _turn, step, _note in held.log],
                         [finale_prep.HOME, finale_prep.CHECK, finale_prep.STOPPED])


if __name__ == "__main__":
    unittest.main()
