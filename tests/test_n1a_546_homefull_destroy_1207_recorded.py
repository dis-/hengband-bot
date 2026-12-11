"""n1-a life-546 2026-12-07 14:38:30 store-settled: the overweight relief with the Home full
destroyed a ration, walked a spare realm book {@ma!k} to two shops that could not sell it, then sent
``01ka`` for it and the game's 「本当に...ですか?」 confirmation stopped the bot (recorded).

Recorded: tests/fixtures/n1a-546-homefull-destroy-1207 (tests/extract_n1a_546_homefull_destroy_1207
_fixture.py): the boards of the incident capture (Amberite Rogue Lv50, build bot-cc63d7620,
6,611,061 gold): the last dungeon board (Angband 45F, recalling), decision 964's town board (turn
14961838: 227.5 lb carried, limit 185.0 lb, 221.9 lb tolerated, player-speed.cpp:43-51), decision
976's (the stop), the ``~9`` Home list (240 of 240 rows) and the store pages the visit showed.

DECLARED RECONSTRUCTED: the capture holds no town-arrival checkpoint.  The policy is the same
character's town-arrival checkpoint of 12:34:17 the same day (tests/fixtures/n1a-546-temple-
restock-1207, build bot-3daf181b7), driven through the recorded last dungeon board so that the
recorded town board begins a new town visit, then given the recorded Home list (consumed as the
live CLI consumed it at turn 14961835).  The simulated visit (tests/support/town_visit_sim.py,
DECLARED CONSTRUCTED: the stores' observable effects only) starts from decision 964's board with
the MP full (DECLARED CONSTRUCTED: the simulation recovers no MP, and ``town:recover`` would rest
forever) and ends when the visit leaves this town's stores (the cross-town shopping walk).

1. The recording: the weights, the protected book at ``a`` on the stop board, the Home's 240 rows.
2. The book's destruction composes no key: ``!k`` asks the game to confirm the destroy
   (inventory-util.cpp:155-184 get_item_allow), so the reservation refuses the sink
   (never_dispose ``inscription_refused``).
3. An own realm book is no surplus even without its inscription (realm_spell_book ``own_book``).
4. The order: the 25.0 lb ウルクのスプリント・メイル goes to a buyer first (item_fate
   ``weight_relief_order``), not the ration and the book (cheapest first).
5. A ware the sale cannot tag has no buyer (policy_shop ``_sale_tag_bindable``): no walk that
   ends in shop:sale-inscription-unavailable-leave.
6. The visit from decision 964's board: the mail is sold, the load departs under the waiver, no
   book is sold or destroyed, no stop.  Since the supervisor's 2026-12-07 supply cap
   (home_supply_cap) the full-Home relief and the cap tidy also sell rows of 99 Potions of Speed
   past the kind's keep (pinned with sale prices in tests/test_home_supply_cap_1207_recorded.py).

Held at the recorded rod keepers (tests/support/whole_rod_stacks.py, DECLARED CONSTRUCTED): the
character carries 28 Rods of Teleport Other and 11 Rods of Detection, past the keepers' counts of
2026-12-11 (1 and 3); under them the rods are surplus that the relief sells first, which is
tests/test_n1a_546_rod_hoard_1211_recorded.py's subject, not this one's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import home_cap, item_fate, overweight_departure, realm_spell_book
from hengbot.cli import _consume_response_sequence
from hengbot.item_reservation import NEVER_DISPOSED_OWNER, reservation_verdict
from hengbot.model import STORE_ALCHEMIST, STORE_ARMOURY, STORE_MAGIC, parse_snapshot
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post
from support import whole_rod_stacks

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-homefull-destroy-1207"
POLICY = Path(__file__).with_name("fixtures") / "n1a-546-temple-restock-1207"
BOARDS = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
BOOK, MAIL, RATION = "a", "v", "f"
BOOK_TVAL = 91
LIMIT = 150
STOPPING = ("halt", "blocked", "deadline", "town:stop", "livelock")
LEFT_TOWN = "town:cross-town-shopping"


def restored():
    """(policy, driver, scratch holder): the arrival checkpoint driven over the dungeon board and
    given the recorded Home list."""
    holder = TemporaryDirectory()
    scratch = Path(holder.name)
    driver = cli_driver(scratch)
    policy, _journal, _steps = load(POLICY, scratch, driver=driver)
    dungeon = policy.with_known_skill_exp(
        parse_snapshot(copy.deepcopy(BOARDS["dungeon"]), policy._monrace_knowledge))
    with contextlib.redirect_stdout(io.StringIO()):
        key = driver(policy, dungeon, policy.choose_key(dungeon))
    post(policy, key)
    _consume_response_sequence([json.dumps(BOARDS["knowledge"], ensure_ascii=False) + "\n"],
                               policy, lambda _key: True, policy._monrace_knowledge,
                               parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
    return policy, driver, holder


def board(policy, name, edit=None):
    raw = copy.deepcopy(BOARDS[name])
    if edit is not None:
        edit(raw)
    return policy.with_known_skill_exp(parse_snapshot(raw, policy._monrace_knowledge))


def item(snapshot, slot):
    return next(entry for entry in snapshot.inventory if entry.slot == slot)


class HomeFullDestroy546RecordedTest(unittest.TestCase):
    def setUp(self):
        self.policy, self.driver, holder = restored()
        self.addCleanup(holder.cleanup)

    def test_the_recording(self):
        policy = self.policy
        heavy = board(policy, "overweight")
        self.assertEqual((policy._inventory_weight(heavy), policy._inventory_weight_limit(heavy),
                          overweight_departure.tolerated_weight(1850)), (2275, 1850, 2219))
        stop = board(policy, "stop")
        book = item(stop, BOOK)
        self.assertEqual((book.tval, book.sval, book.count, book.inscription), (91, 0, 2, "@ma!k"))
        self.assertEqual(len(BOARDS["knowledge"]["knowledge"]["items"]), 240)
        home = BOARDS["pages"]["7"]
        self.assertEqual((home["stock_num"], home["capacity"]), (240, 240))
        self.assertEqual(len(policy._home_knowledge_items), 240)

    def test_the_protected_book_is_never_destroyed(self):
        policy = self.policy
        stop = board(policy, "stop")
        book = item(stop, BOOK)
        for sink in ("overweight-surplus", "destroy"):
            self.assertEqual(reservation_verdict(policy, stop, book, "shop-sell", sink).owner,
                             NEVER_DISPOSED_OWNER, sink)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(policy._town_item_command_entry_key(
                stop, "overweight-surplus", book, "shop-sell"))
        # The ration {@0} is no protection: its destroy still composes.
        self.assertIsNone(reservation_verdict(policy, stop, item(stop, RATION), "shop-sell",
                                              "overweight-surplus").owner)

    def test_an_own_realm_book_is_no_surplus_without_its_inscription(self):
        policy = self.policy

        def strip(raw):  # DECLARED CONSTRUCTED: the books without their inscriptions
            for entry in raw["inventory"]:
                if entry["tval"] == BOOK_TVAL:
                    entry["inscription"] = ""
                    entry["name"] = entry["name"].split(" {")[0]
        bare = board(policy, "overweight", strip)
        self.assertTrue(realm_spell_book.own_book(policy, bare, item(bare, BOOK)))
        slots = [entry[2].slot for entry in policy._weight_relief_selection(bare).surplus]
        self.assertNotIn(BOOK, slots)
        shed = overweight_departure.shed_candidates(
            policy, bare, list(policy._weight_relief_selection(bare).surplus))
        self.assertFalse([entry for entry in shed if entry[2].tval == BOOK_TVAL])

    def test_the_mail_is_sold_before_anything_is_destroyed(self):
        policy = self.policy
        heavy = board(policy, "overweight")
        surplus = list(policy._weight_relief_selection(heavy).surplus)
        self.assertEqual(surplus[0][2].slot, MAIL)
        self.assertIn(STORE_ARMOURY, surplus[0][4])
        self.assertEqual(surplus[0][0], 18100)
        self.assertNotIn(BOOK, [entry[2].slot for entry in surplus])
        # Its sale alone brings the load under the tolerated weight.
        self.assertLessEqual(policy._inventory_weight(heavy) - surplus[0][2].weight, 2219)

    def test_a_ware_the_sale_cannot_tag_has_no_buyer(self):
        policy = self.policy

        def untag(raw):  # DECLARED CONSTRUCTED: a command binding without the protection
            entry = next(entry for entry in raw["inventory"] if entry["slot"] == BOOK)
            entry["inscription"], entry["name"] = "@ma", "Lv1 仙術の魔法書[入門書] {@ma}"
        bound = board(policy, "overweight", untag)
        with mock.patch.object(realm_spell_book, "own_book", return_value=False):
            row = next(entry for entry in policy._overweight_surplus_candidates(bound)
                       if entry[2].slot == BOOK)
        self.assertFalse(policy._sale_tag_bindable(row[2]))
        self.assertEqual(row[4], ())

    def test_the_visit_sells_the_mail_and_departs(self):
        policy = self.policy
        raw = copy.deepcopy(BOARDS["overweight"])
        raw["player"]["mp"] = raw["player"]["max_mp"]  # DECLARED CONSTRUCTED (module docstring)
        visit = TownVisit(policy, raw, pages=BOARDS["pages"],
                          shelf=BOARDS["knowledge"]["knowledge"]["items"],
                          home_answer=BOARDS["knowledge"], driver=self.driver,
                          scratch=Path(self.policy._overweight_surplus_record_path).parent)
        left = False
        for _ in range(LIMIT):
            _board, key = visit.decide()
            if (policy.last_reason or "").startswith(LEFT_TOWN):
                left = True
                break
            if not key:
                continue
            try:
                following = visit.reply(key)
            except UnknownKey as error:
                self.fail((error, visit.rows[-6:]))
            post(policy, key)
            visit.raw = following
            if key.startswith("~9"):
                visit.consume_home_answer()
        reasons = [reason for _key, reason in visit.rows]
        self.assertTrue(left, visit.rows)
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)], reasons)
        self.assertNotIn("shop:sale-inscription-unavailable-leave", reasons)
        self.assertFalse([event for event in visit.events if event[0] == "destroy"], visit.events)
        sold = [event for event in visit.events if event[0] == "sell"]
        # The mail; and (supervisor 2026-12-07, home_supply_cap) the Speed rows of 99 past the
        # kind's keep, which pile onto no carried stack: three by the full-Home relief, then
        # the cap tidy's until the sell stage closes (this simulation pays no gold, so no sale
        # is progress); the ring and the amulet the freed rows let the deposits move.  The cap
        # tidy sold 3 rows until 2026-12-11, while the sale's attempt count (policy_shop
        # ``_store_sell_key``) advanced on every composition (each row of 99 is the same ware at
        # the same count); counting refused sales only, it sells 7 (n1a-546-rod-hoard-1211).
        self.assertEqual([(event[1], event[2].split(" ")[0]) for event in sold],
                         [(STORE_ALCHEMIST, "スピードの薬"), (STORE_ARMOURY, "ウルクのスプリント・メイル"),
                          (STORE_MAGIC, "器用さの指輪"), (STORE_ALCHEMIST, "スピードの薬"),
                          (STORE_ALCHEMIST, "スピードの薬"), (STORE_MAGIC, "知能のアミュレット"),
                          *[(STORE_ALCHEMIST, "スピードの薬")] * 7])
        self.assertEqual(visit.refusals, [])
        # 235 rows with the 3 cap-tidy sales of before 2026-12-11; 232 after the 7 (above).
        self.assertEqual(len(visit.shelf), 232)
        # No book is sold or destroyed; the spare [入門書] goes onto the Home's row of it.
        books = [(entry["sval"], entry["count"]) for entry in visit.raw["inventory"]
                 if entry["tval"] == BOOK_TVAL]
        self.assertEqual(books, [(0, 1), (1, 1), (2, 1), (3, 2)])
        self.assertIn(("deposit", "Lv1 仙術の魔法書[入門書] {@ma!k}", 1),
                      [event[:3] for event in visit.events])
        waiver = getattr(policy, overweight_departure.NAME)
        self.assertEqual((waiver["weight"], waiver["limit"], waiver["allowed"], waiver["cause"]),
                         (2023, 1850, 2219, "no-legal-relief"))   # 202.3 lb: the ring sold too
        # The Home's cap tidy ran this visit (tests/test_home_supply_cap_1207_recorded.py pins it).
        self.assertEqual(home_cap._state(policy)["ended"], policy._town_visit_epoch)

    def test_the_home_rows(self):
        """Why the Home stays at 240/240: what fills it and what its fates release."""
        policy = self.policy
        heavy = board(policy, "overweight")
        items = policy._home_knowledge_items
        fates = [item_fate.fate(policy, heavy, entry, item_fate.SHELF) for entry in items]
        self.assertEqual({fate: fates.count(fate) for fate in set(fates)},
                         {"home": 234, "identify": 4, "sell": 2})
        # The two cursed artifacts, and (supervisor 2026-12-07, home_supply_cap) the ten
        # uninscribed rows of 99 Potions of Speed past the kind's keep of 99
        # (tests/test_home_supply_cap_1207_recorded.py).
        self.assertEqual(home_cap.shed_count(policy, heavy), 2 + 10)
        artifacts = [entry for entry in items if entry.is_artifact]
        self.assertEqual(len(artifacts), 122)
        speed = [entry for entry in items if (entry.tval, entry.sval) == (75, 29)]
        self.assertEqual((len(speed), sum(entry.count for entry in speed)), (19, 1832))
        # The two "sell" rows are cursed artifacts no store buys (value 0).
        sell = [entry for entry, fate in zip(items, fates) if fate == "sell"]
        self.assertTrue(all(entry.is_artifact and item_fate.sale_value(policy, entry) == 0
                            for entry in sell))

    def test_nothing_left_to_shed_departs(self):
        policy = self.policy

        def bare(raw):  # DECLARED CONSTRUCTED: the sellable surplus gone, 30.0 lb more worn
            raw["inventory"] = [entry for entry in raw["inventory"]
                                if entry["slot"] not in ("o", "s", "t", "v")]
            for entry in raw["equipment"]:
                if entry.get("slot") == "body":
                    entry["weight"] += 300
        heavy = board(policy, "overweight", bare)
        self.assertGreater(policy._inventory_weight(heavy), 2219)
        with contextlib.redirect_stdout(io.StringIO()):
            key = self.driver(policy, heavy, policy.choose_key(heavy))
        self.assertNotIn("blocked", policy.last_reason or "")
        self.assertFalse(key and key.startswith("0") and key.endswith(BOOK), key)


def setUpModule():
    # The rod keepers the visit was recorded with (module docstring).
    unittest.addModuleCleanup(whole_rod_stacks.patches().close)


if __name__ == "__main__":
    unittest.main()
