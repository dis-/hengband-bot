"""The Staff of *Destruction* is never shed, and is kept out of fire and acid (owner 2026-12-01).

Owner, verbatim: 「n1-a 破壊の杖を何本失ったか数えて、破壊の杖を守るような動きを入れる必要がある」.
n1-a life-546 (Rogue) lost 34 staves in 2.4 days: 15 empty ones sold by the bot at the Magic shop
(policy_shop ``_find_device_sale``) and 19 destroyed in the pack by fire (13), acid (4), chaos
(1) and one unshown cause, every one with the equipment's resistance and no opposition.

The boards here are constructed (DECLARED CONSTRUCTED): a Rogue with the staff in the pack, at
the Magic shop or on a dungeon floor; the recorded sale is replayed in
test_n1a_546_staff_sale_1201_recorded.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from dataclasses import replace

from hengbot import destruction_staff_guard, item_fate, life_records, never_dispose, overweight_departure
from hengbot.class_roles import PLAYER_CLASS_BERSERKER, PLAYER_CLASS_MAGIC_EATER, PLAYER_CLASS_ROGUE
from hengbot.item_reservation import item_available, reservation_verdict
from hengbot.model import (SV_POTION_RESISTANCE, SV_STAFF_DESTRUCTION, TVAL_POTION, TVAL_STAFF,
                           Position)
from hengbot.monrace_knowledge import MonraceKnowledge, MonsterBlow
from hengbot.oneshot_breath import SV_POTION_RESIST_HEAT
from hengbot.policy import HengbotPolicy
from policy_fixtures import grid, hostile, item, player
from hengbot.model import STORE_MAGIC, Snapshot, StoreState

STAFF_NAME = "*破壊*の杖"
FIRE_CASTER, ACID_TOUCH, HARMLESS = 9001, 9002, 9003


def staff(slot="q", charges=0, count=1):
    return item(slot, TVAL_STAFF, SV_STAFF_DESTRUCTION, name=f"{STAFF_NAME} ({charges}回分)",
                charges=charges, pval=charges, count=count)


def potion(slot, sval, count):
    return item(slot, TVAL_POTION, sval, name="potion", count=count)


def town(inventory, class_id=PLAYER_CLASS_ROGUE, store=None):
    return Snapshot(player(10, 10, class_id=class_id), {Position(10, 10): grid(10, 10)}, [],
                    floor_key=(0, 0, 0), town_flag=True, inventory=inventory, store=store)


def resisting(class_id=PLAYER_CLASS_ROGUE, bar=()):
    base = player(10, 10, class_id=class_id, hp=1000, max_hp=1000)
    sources = {"resist_fire": frozenset({"equipment"}), "resist_acid": frozenset({"equipment"})}
    return replace(base, ability_sources=sources, status_bar=tuple(bar))


def dungeon(inventory, monsters=(), messages=(), class_id=PLAYER_CLASS_ROGUE, bar=()):
    return Snapshot(resisting(class_id, bar), {Position(10, 10): grid(10, 10)}, list(monsters),
                    floor_key=(12, 42, 0), town_flag=False, inventory=inventory,
                    messages=tuple(messages))


def knowledge():
    common = dict(max_hp=100, speed=110, can_summon=False, friendly=False, level=40)
    return {FIRE_CASTER: MonraceKnowledge(abilities=frozenset({"BO_FIRE"}), spell_frequency=25, **common),
            ACID_TOUCH: MonraceKnowledge(blows=(MonsterBlow("TOUCH", "ACID", 4, 8),), **common),
            HARMLESS: MonraceKnowledge(abilities=frozenset({"BLINK"}), **common)}


class StaffNeverShedTest(unittest.TestCase):
    """never_dispose ``kept_staff``: the reservation every disposal path reads refuses it."""

    def test_every_disposal_sink_refuses_the_staff_deposit_does_not(self):
        policy = HengbotPolicy()
        for charges in (0, 5):
            board = town([staff(charges=charges)])
            kept = board.inventory[0]
            for sink in sorted(never_dispose.DISPOSAL_SINKS):
                self.assertIsNotNone(reservation_verdict(policy, board, kept, "test", sink).owner,
                                     (charges, sink))
            self.assertTrue(item_available(policy, board, kept, "home-visit", "deposit"))
            self.assertTrue(item_fate.supply_kept(policy, board, kept))

    def test_the_magic_eater_and_the_berserker_keep_their_own_rules(self):
        for class_id in (PLAYER_CLASS_MAGIC_EATER, PLAYER_CLASS_BERSERKER):
            board = town([staff()], class_id=class_id)
            self.assertFalse(never_dispose.kept_staff(board, board.inventory[0]), class_id)

    def test_the_magic_shop_no_longer_buys_the_empty_staff(self):
        # n1-a life-546: 「*破壊*の杖 (0回分) {@0}を $5063で売却しました。」 (and 11 more sales, 15
        # staves): the empty staff was retention surplus and no device rule called it useful.
        policy = HengbotPolicy()
        shop = town([staff()], store=StoreState(store_type=STORE_MAGIC, items=[]))
        self.assertGreater(policy._retention_surplus(shop, shop.inventory[0]), 0)
        self.assertTrue(policy._store_accepts_sale(STORE_MAGIC, shop.inventory[0]))
        self.assertIsNone(policy._find_device_sale(shop))
        self.assertNotIn("q", [sale.slot for sale in policy._current_store_sale_candidates(shop)])

    def test_the_weight_ladder_never_sheds_the_staff(self):
        policy = HengbotPolicy()
        board = town([staff(count=3)])
        policy._inventory_weight_limit = lambda snapshot: 10     # constructed: far over the limit
        policy._inventory_weight = lambda snapshot: 5000
        policy._carried_disposal_preserves_departure = lambda snapshot, item, count: True
        self.assertEqual(overweight_departure.shed_candidates(policy, board, []), [])

    def test_disposal_kinds_of_the_serializer_are_reservation_sinks(self):
        # item_reservation.item_command is the only serializer of item commands (item_sink_lint);
        # each kind that takes an item out of the character's possession is a disposal sink.
        for kind in ("sell", "destroy", "drop", "overweight-surplus", "home-full-sale"):
            self.assertIn(kind, never_dispose.DISPOSAL_SINKS)


class StaffOppositionTest(unittest.TestCase):
    """destruction_staff_guard ``oppose_key``: the drink before the next fire or acid hit."""

    def setUp(self):
        self.policy = HengbotPolicy(monrace_knowledge=knowledge())
        self.caster = replace(hostile(1, 10, 18, race_id=FIRE_CASTER), name="caster")
        self.pack = [potion("a", SV_POTION_RESISTANCE, 10), staff("q", charges=5)]

    def test_an_awake_fire_caster_in_range_drinks_the_resistance(self):
        key = destruction_staff_guard.oppose_key(self.policy, dungeon(self.pack, [self.caster]))
        self.assertIsNotNone(key)
        self.assertEqual(self.policy.last_reason, destruction_staff_guard.QUAFF_REASON)
        self.assertTrue(key.endswith("a"), key)

    def test_resist_heat_answers_fire_first(self):
        pack = [*self.pack, potion("b", SV_POTION_RESIST_HEAT, 2)]
        key = destruction_staff_guard.oppose_key(self.policy, dungeon(pack, [self.caster]))
        self.assertTrue(key.endswith("b"), key)

    def test_acid_touch_in_reach_drinks_and_out_of_reach_does_not(self):
        near = replace(hostile(2, 10, 12, race_id=ACID_TOUCH), name="toucher")
        far = replace(near, position=Position(10, 14))
        self.assertIsNotNone(destruction_staff_guard.oppose_key(self.policy, dungeon(self.pack, [near])))
        self.assertIsNone(destruction_staff_guard.oppose_key(self.policy, dungeon(self.pack, [far])))

    def test_an_unseen_casters_fire_drinks(self):
        board = dungeon(self.pack, messages=("何かがファイア・ボールの呪文を唱えた。",))
        self.assertIsNotNone(destruction_staff_guard.oppose_key(self.policy, board))

    def test_no_drink_when_nothing_is_at_risk_or_nothing_answers(self):
        guard, policy, caster = destruction_staff_guard, self.policy, self.caster
        asleep = replace(caster, asleep=True)
        beyond = replace(caster, position=Position(10, 10 + guard.SPELL_RANGE + 1))
        harmless = replace(caster, race_id=HARMLESS)
        cases = {
            "asleep": dungeon(self.pack, [asleep]),
            "beyond the spell range": dungeon(self.pack, [beyond]),
            "no fire or acid": dungeon(self.pack, [harmless]),
            "opposition running": dungeon(self.pack, [caster], bar=("resist_fire",)),
            "empty staff": dungeon([self.pack[0], staff("q", charges=0)], [caster]),
            "no staff": dungeon(self.pack[:1], [caster]),
            "Resistance at the kept count": dungeon(
                [potion("a", SV_POTION_RESISTANCE, guard.RESISTANCE_KEPT), self.pack[1]], [caster]),
            "Magic-Eater": dungeon(self.pack, [caster], class_id=PLAYER_CLASS_MAGIC_EATER),
        }
        for name, board in cases.items():
            self.assertIsNone(guard.oppose_key(policy, board), name)

    def test_no_drink_without_the_lasting_resistance(self):
        # The game rolls the pack unless both layers hold (player-damage.cpp:225): the drink alone
        # does not save the staff.
        board = dungeon(self.pack, [self.caster])
        bare = replace(board, player=replace(board.player, ability_sources={}))
        self.assertIsNone(destruction_staff_guard.oppose_key(self.policy, bare))


class StaffLedgerTest(unittest.TestCase):
    """life_records ``count_staff_lines``: n1-a life-546's own lines."""

    def test_the_recorded_lines_count(self):
        table = {name: 0 for name in life_records.STAFF_COUNTS}
        life_records.count_staff_lines(table, (
            "*破壊*の杖 (5回分)を $97582で購入しました。",
            "*破壊*の杖(r)を拾った。",
            "*破壊*の杖 (5回分)(r)が壊れてしまった！",
            "*破壊*の杖 (2x 3回分)(p)が一個壊れてしまった！",
            "3本の *破壊*の杖 (3x 0回分) {25%引き, @0}を $13215で売却しました。",
            "*破壊*の杖 (0回分)(r)を売却する。",
            "*破壊*の杖 (0回分)を置いた。(q)",
            "テレポートの巻物(k)が一個壊れてしまった！",
        ))
        self.assertEqual(table, {"bought": 1, "bought_gold": 97582, "picked": 1, "destroyed": 2,
                                 "sold": 3, "sold_gold": 13215, "stolen": 0})


if __name__ == "__main__":
    unittest.main()
