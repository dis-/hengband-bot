import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs

import gzip
import json
from pathlib import Path
from dataclasses import replace
import unittest

from hengbot.equipment_optimizer import (
    EvaluatedLoadout,
    LoadoutMetrics,
    Loadout,
    OwnedEquipment,
    OwnedEquipmentCatalog,
    SLOT_MAIN_HAND,
    SLOT_MAIN_RING,
    SLOT_HEAD,
    SLOT_SUB_RING,
    SLOT_BODY,
    SLOT_SUB_HAND,
    TR_NO_TELE,
    TR_TELEPORT,
    divable_depth,
    enumerate_loadouts,
    optimize_loadout,
    operational_equipment_candidate,
    random_teleport_is_suppressed,
    required_abilities,
    _prefer,
)
from hengbot.equipment_transaction_planner import plan_equipment_transactions
from hengbot.launcher_damage import plain_ammo_turn_damage
from hengbot.warrior_loadout_search import enumerate_warrior_loadouts
from hengbot.model import (
    SV_DRAGON_HELM,
    SV_LITE_FEANOR,
    SV_LITE_LANTERN,
    TVAL_ARROW,
    TVAL_HELM,
    TVAL_LITE,
    InventoryItem,
    parse_snapshot,
)
from hengbot.model import StoreItem


def gear(
    item_id,
    tval,
    *,
    flags=(),
    known=True,
    fully_known=True,
    ego=False,
    artifact=False,
    cursed=False,
    broken=False,
    pseudo_feeling="",
    equipped_slot=None,
    teleport_suppressed=False,
    sval=1,
):
    item = InventoryItem(
        slot=item_id,
        name=item_id,
        count=1,
        tval=tval,
        sval=sval,
        aware=known,
        known=known,
        fully_known=fully_known,
        is_equipment=True,
        is_ego=ego,
        is_artifact=artifact,
        is_cursed=cursed,
        is_broken=broken,
        pseudo_feeling=pseudo_feeling,
        known_flags=frozenset(flags),
    )
    return OwnedEquipment(
        item_id,
        item,
        "equipped" if equipped_slot else "home",
        equipped_slot=equipped_slot,
        random_teleport_suppressed=teleport_suppressed,
    )


def metrics(
    margin, *, dps=None, ranged=0, survival=None, speed=0, secondary=0,
    traits=(),
):
    return LoadoutMetrics(
        expected_dps=margin if dps is None else dps,
        survival_turns=margin if survival is None else survival,
        combat_margin=margin,
        ranged_dps=ranged,
        speed_bonus=speed,
        secondary_value=secondary,
        relevant_traits=frozenset(traits),
    )


class EquipmentOptimizerTest(unittest.TestCase):
    def test_live_launcher_candidates_rank_by_plain_ammo_damage(self):
        """The evaluator's shot with the plain store round decides (owner 2026-11-22
        「射撃武器の比較には店で買える並の矢弾を使って。」); the optimizer has no launcher-only order."""
        fixture = Path(__file__).parent / "fixtures" / (
            "launcher-post-swap-live-2237771.json.gz"
        )
        with gzip.open(fixture, "rt", encoding="utf-8") as stream:
            snapshot = parse_snapshot(json.load(stream), {})
        short_item = next(item for item in snapshot.equipment if item.slot == "bow")
        short = OwnedEquipment(
            "equipped:live-short-bow", short_item, "equipped", equipped_slot="bow"
        )
        # This is the character's Home-owned launcher recorded by the live
        # equipment catalog at the same incident: (+4,+5), sval 23.
        crossbow_item = StoreItem(
            letter="?",
            name="ライト・クロスボウ (x3) (0.80turn) (+4,+5)",
            count=1,
            tval=19,
            sval=23,
            price=0,
            aware=True,
            known=True,
            fully_known=True,
            is_equipment=True,
            to_h=4,
            to_d=5,
        )
        crossbow = OwnedEquipment("home:live-crossbow", crossbow_item, "home")
        candidates = (
            Loadout((("bow", short),), "empty"),
            Loadout((("bow", crossbow),), "empty"),
        )

        def shot(loadout):
            return plain_ammo_turn_damage(
                loadout.item_at("bow").item, skill_thb=snapshot.player.shooting_skill)

        result = optimize_loadout(
            (short, crossbow),
            lambda loadout: metrics(1, ranged=shot(loadout)),
            depth=1,
            current_item_ids=frozenset({short.id}),
            candidate_loadouts=candidates,
            obtainable_ammunition=snapshot.inventory,
        )

        self.assertIsNotNone(result.best)
        chosen = result.best.loadout.item_at("bow")
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.item.sval, 23)
        self.assertGreater(shot(candidates[1]), shot(candidates[0]))

    def setUp(self):
        self.light = gear("light", 39)

    def test_exact_tie_fills_empty_slot_before_current_loadout_bias(self):
        ring = gear("harmless-ring", 45)
        empty = Loadout((("light", self.light),), "empty")
        filled = Loadout(
            (("light", self.light), (SLOT_MAIN_RING, ring)),
            "empty",
        )

        first = optimize_loadout(
            (self.light, ring),
            lambda _loadout: metrics(10),
            depth=1,
            current_item_ids=empty.item_ids,
            candidate_loadouts=(empty, filled),
        )
        self.assertEqual(first.best.loadout.item_ids, filled.item_ids)

        second = optimize_loadout(
            (self.light, ring),
            lambda _loadout: metrics(10),
            depth=1,
            current_item_ids=first.best.loadout.item_ids,
            candidate_loadouts=(filled, empty),
        )
        self.assertEqual(second.best.loadout.item_ids, filled.item_ids)

    def test_pairwise_tie_fills_empty_slot_for_finite_and_infinite_metrics(self):
        ring = gear("harmless-ring", 45)
        empty = Loadout((("light", self.light),), "empty")
        filled = Loadout(
            (("light", self.light), (SLOT_MAIN_RING, ring)),
            "empty",
        )

        for margin in (10.0, float("inf")):
            with self.subTest(margin=margin):
                tied = metrics(margin)
                self.assertTrue(
                    _prefer(
                        EvaluatedLoadout(filled, tied),
                        EvaluatedLoadout(empty, tied),
                        empty.item_ids,
                    )
                )

    def test_strictly_better_empty_loadout_beats_merely_fuller_loadout(self):
        ring = gear("harmless-ring", 45)
        empty = Loadout((("light", self.light),), "empty")
        filled = Loadout(
            (("light", self.light), (SLOT_MAIN_RING, ring)),
            "empty",
        )

        result = optimize_loadout(
            (self.light, ring),
            lambda loadout: metrics(11 if loadout is empty else 10),
            depth=1,
            current_item_ids=filled.item_ids,
            candidate_loadouts=(filled, empty),
        )
        self.assertEqual(result.best.loadout.item_ids, empty.item_ids)

    def test_carried_known_empty_lantern_is_not_operational_candidate(self):
        item = InventoryItem(
            slot="empty-lantern",
            name="empty lantern",
            count=1,
            tval=TVAL_LITE,
            sval=SV_LITE_LANTERN,
            aware=True,
            known=True,
            fully_known=True,
            fuel=0,
            is_equipment=True,
        )
        empty_lantern = OwnedEquipment("empty", item, "pack")

        self.assertFalse(operational_equipment_candidate(empty_lantern))
        self.assertTrue(empty_lantern.exploration_legal)

    def test_enumerates_shield_two_hand_and_dual_wield_configs(self):
        sword = gear("sword", 23)
        axe = gear("axe", 22)
        shield = gear("shield", 34)
        modes = {
            loadout.hand_mode
            for loadout in enumerate_loadouts([self.light, sword, axe, shield])
        }
        self.assertEqual(
            modes,
            {"empty", "one_handed", "two_handed", "weapon_shield", "dual_wield"},
        )

    def test_digging_tool_is_never_a_combat_loadout_weapon(self):
        shovel = gear("shovel", 20)
        sword = gear("sword", 23)
        result = optimize_loadout(
            [self.light, shovel, sword],
            lambda loadout: metrics(
                1000 if "shovel" in loadout.item_ids else len(loadout.item_ids)
            ),
            depth=1,
        )

        self.assertIsNotNone(result.best)
        self.assertNotIn("shovel", result.best.loadout.item_ids)
        self.assertIn("sword", result.best.loadout.item_ids)

    def test_live_catalogue_derives_25_and_retains_fire_katana(self):
        """Live 2026-08-10 shape; dee4194 classified this catalogue at 19."""
        katana = gear("live-katana-rFire", 23, flags=(50,))
        fa_boots = gear("live-home-boots-fa", 30, flags=(46,))
        fa_acid_ring = gear("live-home-ring-fa-rAcid", 45, flags=(46, 48))
        conf_ring = gear("live-home-ring-rConf", 45, flags=(57,))
        cloak = gear("live-home-cloak", 35)
        result = optimize_loadout(
            (
                self.light, katana, fa_boots, fa_acid_ring, conf_ring, cloak,
            ),
            lambda loadout: metrics(
                100 if "live-katana-rFire" in loadout.item_ids else 0,
                dps=100 if "live-katana-rFire" in loadout.item_ids else 0,
            ),
            depth=None, intrinsic_abilities=frozenset(),
        )

        self.assertEqual(
            divable_depth(result.best.loadout, intrinsic_abilities=frozenset()),
            25,
        )
        self.assertEqual(result.chosen_depth, 25)
        self.assertIn("live-katana-rFire", result.best.loadout.item_ids)
        self.assertGreaterEqual(result.chosen_decision.ratio, 1.0)

    def test_august_11_success_shape_still_chooses_band_30_at_full_melee(self):
        required_30 = gear(
            "band-30-resists", 37, flags=(46, 48, 49, 50, 51, 52, 57, 78)
        )
        candidate = Loadout(
            (("light", self.light), (SLOT_BODY, required_30)), "empty"
        )

        result = optimize_loadout(
            (self.light, required_30), lambda _loadout: metrics(100, dps=100),
            depth=None, candidate_loadouts=(candidate,),
        )

        self.assertEqual(result.chosen_depth, 30)
        self.assertEqual(result.chosen_decision.ratio, 1.0)

    def test_deeper_resists_cannot_skip_missing_free_action_band(self):
        chaos_nether = gear("chaos-nether", 37, flags=(60, 62))
        loadout = Loadout(
            (("light", self.light), (SLOT_BODY, chaos_nether)), "empty"
        )

        self.assertEqual(divable_depth(loadout), 19)
        result = optimize_loadout(
            (self.light, chaos_nether), lambda _loadout: metrics(100),
            depth=None, candidate_loadouts=(loadout,),
        )
        self.assertEqual(result.chosen_depth, 19)
        self.assertNotIn(49, {
            decision.band
            for decision in result.band_decisions
            if decision.refusal_reason is None
        })

    def test_home_free_action_weapon_wins_cumulative_band_at_half_melee(self):
        strong = gear("unconstrained-best", 23)
        safe = gear("home-free-action-resists", 23, flags=(46, 50, 57))
        strong_loadout = Loadout(
            (("light", self.light), (SLOT_MAIN_HAND, strong)), "one_handed"
        )
        safe_loadout = Loadout(
            (("light", self.light), (SLOT_MAIN_HAND, safe)), "one_handed"
        )

        for safe_melee, expected_band, expected_weapon in (
            (50, 25, safe.id),
            (49, 19, strong.id),
        ):
            with self.subTest(safe_melee=safe_melee):
                result = optimize_loadout(
                    (self.light, strong, safe),
                    lambda loadout: metrics(
                        safe_melee if safe.id in loadout.item_ids else 100
                    ),
                    depth=None,
                    candidate_loadouts=(strong_loadout, safe_loadout),
                )
                self.assertEqual(result.chosen_depth, expected_band)
                self.assertIn(expected_weapon, result.best.loadout.item_ids)

    def test_band_19_has_no_requirements(self):
        self.assertEqual(required_abilities(19), frozenset())

    def test_elemental_resists_alone_stop_at_the_free_action_gate(self):
        # The per-range table classified this set to 30; cumulative bands stop
        # at 19 because band 20 still demands free_action and resist_fire.
        elemental = gear(
            "elemental-only", 37, flags={48, 49, 50, 51, 52}
        )
        loadout = Loadout(
            (("light", self.light), (SLOT_BODY, elemental)), "empty"
        )

        self.assertEqual(divable_depth(loadout), 19)

    def test_usable_light_in_pool_rejects_stronger_lightless_loadout(self):
        lighted = Loadout((("light", self.light),), "empty")
        lightless = Loadout((), "empty")
        result = optimize_loadout(
            (self.light,),
            lambda loadout: metrics(1 if loadout is lighted else 100),
            depth=None,
            candidate_loadouts=(lightless, lighted),
        )

        self.assertIs(result.best.loadout, lighted)
        self.assertTrue(all(
            decision.band != 19 or decision.satisfying_set_existed
            for decision in result.band_decisions
        ))

    def test_depth_descent_retries_the_immediately_shallower_band(self):
        # 59: the 70F shard row (2026-11-28).
        cumulative_50 = (46, 48, 49, 50, 51, 52, 57, 59, 60, 62, 78, 79)
        deep = gear("weak-speed-gate", 32, flags=cumulative_50)
        strong = gear("strong-50-band", 23, flags=cumulative_50)
        candidates = (
            Loadout((("light", self.light), (SLOT_HEAD, deep)), "empty"),
            Loadout((("light", self.light), (SLOT_MAIN_HAND, strong)), "one_handed"),
        )

        def evaluate(loadout):
            if "weak-speed-gate" in loadout.item_ids:
                return metrics(10, dps=10, speed=25)
            # +10: the 70F speed row (2026-11-26; 70-90F since 2026-11-28) keeps the strong set in
            # the 90 band.
            return metrics(100, dps=100, speed=10)

        result = optimize_loadout(
            (self.light, deep, strong), evaluate, depth=None, has_destruction=True,
            candidate_loadouts=candidates,
            # The helmet is only a flag carrier for the band descent; the
            # hand-built candidate list has no helmet+weapon set, so the
            # empty-armour-slot fill rule is switched off for this pin.
            require_armor_slots=frozenset(),
            # The weaponless speed set is a flag carrier too: the combat-weapon requirement
            # (holds_combat_weapon, 2026-11-28) is switched off for this pin.
            require_weapon=False,
        )

        self.assertEqual(result.chosen_depth, 90)
        self.assertEqual(result.band_decisions[0].refusal_reason, "melee-ratio")
        self.assertIsNone(result.band_decisions[1].refusal_reason)

    def test_requirement_free_band_terminates_for_empty_catalogue(self):
        naked = Loadout((), "empty")
        result = optimize_loadout(
            (), lambda _loadout: metrics(0, dps=0), depth=None,
            candidate_loadouts=(naked,),
        )

        self.assertEqual(result.chosen_depth, 19)
        self.assertIs(result.best.loadout, naked)
        self.assertEqual(result.band_decisions[-1].band, 19)
        self.assertTrue(result.band_decisions[-1].satisfying_set_existed)
        self.assertIsNone(result.band_decisions[-1].refusal_reason)

    def test_requirement_free_band_keeps_nonempty_lightless_loadout(self):
        katana = gear("lightless-katana", 23)
        result = optimize_loadout(
            (katana,), lambda loadout: metrics(len(loadout.item_ids)), depth=None,
        )

        self.assertIsNotNone(result.best)
        self.assertEqual(result.best.loadout.item_ids, frozenset({"lightless-katana"}))
        self.assertEqual(result.chosen_depth, 19)
        band_19 = next(
            decision for decision in result.band_decisions if decision.band == 19
        )
        self.assertTrue(band_19.satisfying_set_existed)

    def test_cursed_only_light_allows_best_lightless_loadout(self):
        cursed_light = gear("cursed-light", 39, cursed=True)
        katana = gear("cursed-light-katana", 23)
        result = optimize_loadout(
            (cursed_light, katana),
            lambda loadout: metrics(len(loadout.item_ids)),
            depth=None,
        )

        self.assertIsNotNone(result.best)
        self.assertEqual(
            result.best.loadout.item_ids, frozenset({"cursed-light-katana"})
        )
        self.assertEqual(result.chosen_depth, 19)
        band_19 = next(
            decision for decision in result.band_decisions if decision.band == 19
        )
        self.assertTrue(band_19.satisfying_set_existed)

    def test_constrained_depth_reports_classified_band_ceiling(self):
        chaos = gear("chaos", 45, flags=(46, 48, 49, 50, 51, 52, 57, 62, 78))
        result = optimize_loadout(
            (self.light, chaos), lambda _loadout: metrics(1), depth=31,
        )

        self.assertIsNotNone(result.best)
        # 31-35F since the nether row moved to 36F (2026-11-26).
        self.assertEqual(result.chosen_depth, 35)

    def test_zero_melee_classifies_on_abilities_alone(self):
        ring = gear("ability-only", 45, flags=(46, 50, 57))
        result = optimize_loadout(
            (self.light, ring), lambda _loadout: metrics(1, dps=0), depth=None,
        )

        self.assertEqual(result.chosen_depth, 25)
        self.assertIsNone(result.band_decisions[-1].ratio)

    def test_band_telemetry_records_every_considered_band(self):
        result = optimize_loadout(
            (self.light,), lambda _loadout: metrics(7, dps=7), depth=None,
            candidate_loadouts=(Loadout((("light", self.light),), "empty"),),
        )

        self.assertEqual(
            [decision.band for decision in result.band_decisions],
            [91, 90, 80, 69, 49, 35, 30, 25, 20, 19],
        )
        self.assertTrue(all(
            decision.melee_free == 7 for decision in result.band_decisions
        ))
        self.assertTrue(all(
            decision.refusal_reason == "no-set"
            for decision in result.band_decisions[:-1]
        ))

    def test_ranged_dps_breaks_otherwise_equal_launcher_tie(self):
        short = gear("short", 19, sval=12, equipped_slot="bow")
        xbow = gear("xbow", 19, sval=23)
        result = optimize_loadout(
            [self.light, short, xbow],
            lambda loadout: metrics(
                1, ranged=2 if "xbow" in loadout.item_ids else 1
            ),
            depth=1,
            current_item_ids=frozenset({"short"}),
        )

        self.assertIsNotNone(result.best)
        self.assertIn("xbow", result.best.loadout.item_ids)

    def test_ranged_dps_owns_launcher_only_comparison(self):
        short = gear("short", 19, sval=12, equipped_slot="bow")
        xbow = gear("xbow", 19, sval=23)

        def evaluate(loadout):
            if "xbow" in loadout.item_ids:
                return metrics(1, dps=9, ranged=20)
            if "short" in loadout.item_ids:
                return metrics(1, dps=10, ranged=10)
            return metrics(1, dps=0, ranged=0)

        result = optimize_loadout(
            [self.light, short, xbow],
            evaluate,
            depth=1,
            current_item_ids=frozenset({"light", "short"}),
        )

        self.assertIsNotNone(result.best)
        self.assertIn("xbow", result.best.loadout.item_ids)

    def test_one_percent_margin_band_preserves_large_might_crown_dps_gain(self):
        helmet = gear("helmet", 32, equipped_slot=SLOT_HEAD)
        might_crown = gear("might-crown", 32)
        candidates = (
            Loadout((("light", self.light), (SLOT_HEAD, helmet)), "empty"),
            Loadout((("light", self.light), (SLOT_HEAD, might_crown)), "empty"),
        )

        def evaluate(loadout):
            if "might-crown" in loadout.item_ids:
                return metrics(
                    137.21,
                    dps=82.34,
                    survival=138.14,
                    secondary=-0.1036,
                )
            return metrics(
                138.46,
                dps=62.74,
                survival=139.68,
                secondary=-0.1010,
            )

        result = optimize_loadout(
            [self.light, helmet, might_crown],
            evaluate,
            depth=1,
            current_item_ids=frozenset({"light", "helmet"}),
            candidate_loadouts=candidates,
        )

        self.assertIsNotNone(result.best)
        self.assertIn("might-crown", result.best.loadout.item_ids)

    def test_might_crown_dps_gain_beats_small_survival_gain_outside_margin_band(self):
        helmet = gear("helmet", 32, equipped_slot=SLOT_HEAD)
        might_crown = gear("might-crown", 33)
        candidates = (
            Loadout((("light", self.light), (SLOT_HEAD, helmet)), "empty"),
            Loadout((("light", self.light), (SLOT_HEAD, might_crown)), "empty"),
        )

        def evaluate(loadout):
            if "might-crown" in loadout.item_ids:
                return metrics(
                    251.20398785282805,
                    dps=93.09549825664416,
                    survival=251.70886602937142,
                    secondary=-0.03877355784302404,
                )
            return metrics(
                257.9814478085021,
                dps=62.3765577117008,
                survival=258.7349662315842,
                secondary=-0.036963237030862704,
            )

        result = optimize_loadout(
            [self.light, helmet, might_crown],
            evaluate,
            depth=1,
            current_item_ids=frozenset({"light", "helmet"}),
            candidate_loadouts=candidates,
        )

        self.assertIsNotNone(result.best)
        self.assertIn("might-crown", result.best.loadout.item_ids)

    def test_non_transitive_offense_survival_field_has_order_stable_winner(self):
        weapons = [
            gear("orson", 22),
            gear("takkion", 23),
            gear("defender", 23),
        ]
        candidates = tuple(
            Loadout((("light", self.light), ("main_hand", weapon)), "one_handed")
            for weapon in weapons
        )
        scores = {
            "orson": metrics(65.96, dps=124.31, survival=66.47),
            "takkion": metrics(67.46, dps=81.91, survival=68.24),
            "defender": metrics(69.69, dps=65.75, survival=70.65),
        }

        def evaluate(loadout):
            weapon_id = next(
                item_id
                for item_id in ("orson", "takkion", "defender")
                if item_id in loadout.item_ids
            )
            return scores[weapon_id]

        winners = set()
        for ordered in (candidates, tuple(reversed(candidates))):
            result = optimize_loadout(
                [self.light, *weapons],
                evaluate,
                depth=1,
                candidate_loadouts=ordered,
            )
            self.assertIsNotNone(result.best)
            winners.add(result.best.loadout.item_at("main_hand").id)

        # All three weapons survive far longer than SUFFICIENT_SURVIVAL_TURNS,
        # so under the survival-sufficiency model the offense-first filters pick
        # the highest-DPS weapon (orson, 124.31).  The property under test is
        # unchanged: the winner is stable regardless of catalog order.
        self.assertEqual(winners, {"orson"})

    def test_high_dps_weapon_beats_tankier_weapon_above_survival_floor(self):
        # Live 2026-07-24 regression: a 西方国の大鎌 with ~40% more melee DPS
        # (95.30 vs 67.86) lost to a Defender broad axe purely because its
        # survival was ~6% lower (149 vs 159), tripping the old survival
        # 5%-of-max pre-filter that culled it before DPS was ever weighed.  Both
        # weapons survive far above SUFFICIENT_SURVIVAL_TURNS, so the higher-DPS
        # weapon must now win.
        scythe = gear("scythe", 22)
        axe = gear("axe", 22, equipped_slot=SLOT_MAIN_HAND)
        candidates = (
            Loadout((("light", self.light), (SLOT_MAIN_HAND, scythe)), "one_handed"),
            Loadout((("light", self.light), (SLOT_MAIN_HAND, axe)), "one_handed"),
        )

        def evaluate(loadout):
            if "scythe" in loadout.item_ids:
                return metrics(148.0, dps=95.30, survival=149.0)
            return metrics(158.0, dps=67.86, survival=159.0)

        result = optimize_loadout(
            [self.light, scythe, axe],
            evaluate,
            depth=1,
            current_item_ids=frozenset({"light", "axe"}),
            candidate_loadouts=candidates,
        )

        self.assertIsNotNone(result.best)
        self.assertIn("scythe", result.best.loadout.item_ids)

    def test_tankier_weapon_wins_when_no_loadout_clears_survival_floor(self):
        # Safety net: below the survival-sufficiency floor the field is genuinely
        # dangerous, so survival must still dominate and the bot must not pick a
        # fragile glass cannon even though it deals more damage.
        scythe = gear("scythe", 22)
        axe = gear("axe", 22, equipped_slot=SLOT_MAIN_HAND)
        candidates = (
            Loadout((("light", self.light), (SLOT_MAIN_HAND, scythe)), "one_handed"),
            Loadout((("light", self.light), (SLOT_MAIN_HAND, axe)), "one_handed"),
        )

        def evaluate(loadout):
            if "scythe" in loadout.item_ids:
                return metrics(9.0, dps=95.30, survival=10.0)
            return metrics(24.0, dps=67.86, survival=25.0)

        result = optimize_loadout(
            [self.light, scythe, axe],
            evaluate,
            depth=1,
            candidate_loadouts=candidates,
        )

        self.assertIsNotNone(result.best)
        self.assertIn("axe", result.best.loadout.item_ids)

    def test_light_crossbow_is_preferred_over_short_bow(self):
        short = gear("short", 19, sval=12, equipped_slot="bow")
        xbow = gear("xbow", 19, sval=23)

        result = optimize_loadout(
            [self.light, short, xbow],
            lambda loadout: metrics(
                1,
                ranged=100 if "short" in loadout.item_ids else 10,
            ),
            depth=1,
            current_item_ids=frozenset({"light", "short"}),
        )

        self.assertIsNotNone(result.best)
        self.assertIn("xbow", result.best.loadout.item_ids)

    def test_light_crossbow_preference_survives_other_slot_differences(self):
        short = gear("short", 19, sval=12, equipped_slot="bow")
        xbow = gear("xbow", 19, sval=23)
        weak_body = gear("weak-body", 36)
        strong_body = gear("strong-body", 36)
        candidates = (
            Loadout(
                (("light", self.light), ("bow", short), ("body", strong_body)),
                "empty",
            ),
            Loadout(
                (("light", self.light), ("bow", xbow), ("body", weak_body)),
                "empty",
            ),
        )

        result = optimize_loadout(
            [self.light, short, xbow, weak_body, strong_body],
            lambda loadout: metrics(
                100 if "short" in loadout.item_ids else 1,
                ranged=100 if "short" in loadout.item_ids else 1,
            ),
            depth=1,
            candidate_loadouts=candidates,
        )

        self.assertIn("xbow", result.best.loadout.item_ids)

    def test_high_grade_short_bow_uses_normal_ranged_comparison(self):
        short = gear(
            "short",
            19,
            sval=12,
            equipped_slot="bow",
            pseudo_feeling="excellent",
        )
        xbow = gear("xbow", 19, sval=23)

        result = optimize_loadout(
            [self.light, short, xbow],
            lambda loadout: metrics(
                1,
                ranged=100 if "short" in loadout.item_ids else 10,
            ),
            depth=1,
            current_item_ids=frozenset({"light", "short"}),
        )

        self.assertIsNotNone(result.best)
        self.assertIn("short", result.best.loadout.item_ids)

    def test_never_uses_one_physical_ring_twice(self):
        ring = gear("ring", 45)
        loadouts = list(enumerate_loadouts([self.light, ring]))
        self.assertTrue(any(loadout.item_ids == {"light", "ring"} for loadout in loadouts))
        self.assertTrue(all(len(loadout.slots) == len(loadout.item_ids) for loadout in loadouts))

    def test_global_synergy_beats_individually_stronger_weapon(self):
        raw_weapon = gear("raw", 23)
        utility_weapon = gear("utility", 23)
        raw_armour = gear("raw-armour", 36)
        synergy_armour = gear("synergy-armour", 36)

        def evaluate(loadout):
            ids = loadout.item_ids
            score = 10.0
            if "raw" in ids:
                score += 5.0
            if "utility" in ids:
                score += 4.0
            if "raw-armour" in ids:
                score += 4.0
            if "synergy-armour" in ids:
                score += 3.0
            if {"utility", "synergy-armour"}.issubset(ids):
                score += 5.0
            return metrics(score)

        result = optimize_loadout(
            [self.light, raw_weapon, utility_weapon, raw_armour, synergy_armour],
            evaluate,
            depth=1,
        )
        self.assertIsNotNone(result.best)
        self.assertIn("utility", result.best.loadout.item_ids)
        self.assertIn("synergy-armour", result.best.loadout.item_ids)

    def test_depth_requirements_apply_to_complete_loadout_union(self):
        fire = gear("fire-ring", 45, flags={50})
        confusion = gear("confusion-amulet", 40, flags={57})
        free_action = gear("free-action-gloves", 31, flags={46})
        result = optimize_loadout(
            [self.light, fire, confusion, free_action],
            lambda loadout: metrics(float(len(loadout.item_ids))),
            depth=21,
        )
        self.assertEqual(
            result.best.loadout.item_ids,
            {"light", "fire-ring", "confusion-amulet", "free-action-gloves"},
        )

    def test_depth_20_requires_free_action_and_fire_but_not_confusion(self):
        fire = gear("fire-ring", 45, flags={50})
        free_action = gear("free-action-gloves", 31, flags={46})
        result = optimize_loadout(
            [self.light, fire, free_action],
            lambda loadout: metrics(float(len(loadout.item_ids))),
            depth=20,
        )

        self.assertIsNotNone(result.best)
        self.assertEqual(
            result.best.loadout.item_ids,
            {"light", "fire-ring", "free-action-gloves"},
        )

    def test_no_teleport_is_never_an_exploration_candidate(self):
        blocked = gear("blocked", 23, flags={TR_NO_TELE})
        safe = gear("safe", 23)
        result = optimize_loadout(
            [self.light, blocked, safe],
            lambda loadout: metrics(100 if "blocked" in loadout.item_ids else 1),
            depth=1,
        )
        self.assertNotIn("blocked", result.best.loadout.item_ids)

    def test_random_teleport_requires_verified_suppression(self):
        unsafe = gear("unsafe", 23, flags={TR_TELEPORT})
        safe = gear(
            "safe-teleport",
            23,
            flags={TR_TELEPORT},
            teleport_suppressed=True,
        )
        loadouts = list(enumerate_loadouts([self.light, unsafe, safe]))
        self.assertTrue(all("unsafe" not in loadout.item_ids for loadout in loadouts))
        self.assertTrue(any("safe-teleport" in loadout.item_ids for loadout in loadouts))

    def test_plain_partial_known_item_is_exploration_legal_without_suppression(self):
        plain = gear("plain", 19, fully_known=False)

        self.assertTrue(plain.exploration_legal)

    def test_partial_known_ego_requires_verified_suppression(self):
        unsafe = gear("unsafe-ego", 23, ego=True, fully_known=False)
        safe = gear(
            "safe-ego",
            23,
            ego=True,
            fully_known=False,
            teleport_suppressed=True,
        )

        self.assertFalse(unsafe.exploration_legal)
        self.assertTrue(safe.exploration_legal)

    def test_partial_known_artifact_requires_verified_suppression(self):
        artifact = gear("artifact", 23, artifact=True, fully_known=False)

        self.assertFalse(artifact.exploration_legal)

    def test_fully_known_random_teleport_requires_verified_suppression(self):
        unsafe = gear("unsafe-teleport", 23, flags={TR_TELEPORT})
        safe = gear(
            "safe-teleport",
            23,
            flags={TR_TELEPORT},
            teleport_suppressed=True,
        )

        self.assertFalse(unsafe.exploration_legal)
        self.assertTrue(safe.exploration_legal)

    def test_unevaluable_items_are_not_exploration_legal(self):
        cursed = gear("cursed", 23, cursed=True)
        broken = gear("broken", 23, broken=True)
        unknown = gear("unknown", 23, known=False, fully_known=False)

        self.assertFalse(cursed.exploration_legal)
        self.assertFalse(broken.exploration_legal)
        self.assertFalse(unknown.exploration_legal)

    def test_known_uncursed_ego_is_evaluated_after_teleport_suppression(self):
        equipped = gear("equipped", 23, equipped_slot=SLOT_MAIN_HAND)
        ego = gear(
            "ego", 23, ego=True, fully_known=False, teleport_suppressed=True
        )
        result = optimize_loadout(
            [self.light, equipped, ego],
            lambda loadout: metrics(100 if "ego" in loadout.item_ids else 1),
            depth=1,
            current_item_ids=frozenset({"light", "equipped"}),
        )
        self.assertTrue(ego.evaluable)
        self.assertTrue(ego.identification_incomplete)
        self.assertTrue(ego.exploration_legal)
        self.assertEqual(result.incomplete_item_ids, frozenset())
        self.assertGreater(result.combinations_considered, 0)
        self.assertIn("ego", result.best.loadout.item_ids)
        self.assertFalse(result.timed_out)

    def test_partial_known_item_requires_hidden_teleport_suppression(self):
        helm = gear(
            "dragon-helm",
            TVAL_HELM,
            sval=SV_DRAGON_HELM,
            fully_known=False,
        )
        suppressed = gear(
            "suppressed-dragon-helm",
            TVAL_HELM,
            sval=SV_DRAGON_HELM,
            fully_known=False,
            teleport_suppressed=True,
        )
        self.assertTrue(helm.evaluable)
        self.assertFalse(helm.exploration_legal)
        self.assertTrue(suppressed.exploration_legal)

    def test_cursed_partial_known_item_is_reported_without_blocking_search(self):
        cursed = gear(
            "cursed-ego", 23, ego=True, fully_known=False, cursed=True
        )
        result = optimize_loadout(
            [self.light, cursed], lambda loadout: metrics(1), depth=1
        )
        self.assertFalse(cursed.evaluable)
        self.assertTrue(cursed.identification_incomplete)
        self.assertEqual(result.incomplete_item_ids, {"cursed-ego"})
        self.assertGreater(result.combinations_considered, 0)
        self.assertIsNotNone(result.best)
        self.assertNotIn("cursed-ego", result.best.loadout.item_ids)

    def test_not_known_item_is_reported_without_blocking_search(self):
        unknown = gear("unknown", 23, known=False, fully_known=False)
        result = optimize_loadout(
            [self.light, unknown], lambda loadout: metrics(1), depth=1
        )
        self.assertFalse(unknown.evaluable)
        self.assertTrue(unknown.identification_incomplete)
        self.assertEqual(result.incomplete_item_ids, {"unknown"})
        self.assertGreater(result.combinations_considered, 0)
        self.assertIsNotNone(result.best)
        self.assertNotIn("unknown", result.best.loadout.item_ids)

    def test_written_off_unknown_is_excluded_without_marking_catalog_incomplete(self):
        terrible = gear(
            "terrible", 36, known=False, fully_known=False,
            pseudo_feeling="terrible",
        )
        result = optimize_loadout(
            [self.light, terrible], lambda loadout: metrics(1), depth=1,
            identification_exempt_item_ids=frozenset({"terrible"}),
        )
        self.assertEqual(result.incomplete_item_ids, frozenset())
        self.assertGreater(result.combinations_considered, 0)
        self.assertIsNotNone(result.best)
        self.assertNotIn("terrible", result.best.loadout.item_ids)

    def test_unidentified_average_item_is_ignored_without_blocking(self):
        average = gear(
            "average",
            23,
            known=False,
            fully_known=False,
            pseudo_feeling="average",
        )
        # A sword kind has no flavor: it is aware while unidentified.  An
        # unaware {average} item still awaits identification (owner
        # 2026-11-06, test_ident_jewel_1106_recorded).
        average = replace(average, item=replace(average.item, aware=True))
        result = optimize_loadout(
            [self.light, average], lambda loadout: metrics(1), depth=1
        )
        self.assertFalse(result.timed_out)
        self.assertEqual(result.incomplete_item_ids, frozenset())
        self.assertIsNotNone(result.best)
        self.assertNotIn("average", result.best.loadout.item_ids)

    def test_trusted_average_armour_is_worn_unidentified_with_its_base_ac(self):
        # Owner 2026-11-13: an unidentified {average} armour piece is rated
        # with the base AC its name prints, to_a 0 and no flags, when the
        # C screen shows no bad luck (average_feeling_trusted).
        gloves = gear("gloves", 31, known=False, fully_known=False,
                      pseudo_feeling="average")
        gloves = replace(gloves, item=replace(gloves.item, aware=True, ac=5))
        trusted = replace(gloves, average_feeling_trusted=True)
        self.assertTrue(trusted.evaluable)
        self.assertTrue(trusted.exploration_legal)
        self.assertFalse(gloves.evaluable)
        # A ring's {average} hides its numbers: still identify first.
        ring = gear("ring", 45, known=False, fully_known=False,
                    pseudo_feeling="average")
        self.assertFalse(replace(ring, average_feeling_trusted=True).evaluable)

    def test_cursed_and_broken_items_are_not_candidates(self):
        cursed = gear("cursed", 23, cursed=True)
        broken = gear("broken", 23, broken=True)
        loadouts = list(enumerate_loadouts([self.light, cursed, broken]))
        self.assertTrue(all(not ({"cursed", "broken"} & loadout.item_ids) for loadout in loadouts))

    def test_pinned_cursed_slots_never_move_or_become_empty(self):
        cursed_ring = gear(
            "cursed-ring", 45, cursed=True, equipped_slot=SLOT_MAIN_RING
        )
        cursed_weapon = gear(
            "cursed-weapon", 23, cursed=True, equipped_slot=SLOT_MAIN_HAND
        )
        cursed_body = gear(
            "cursed-body", 36, cursed=True, equipped_slot=SLOT_BODY
        )
        alternatives = [gear("ring", 45), gear("weapon", 23), gear("body", 36)]
        pinned = {
            SLOT_MAIN_RING: cursed_ring,
            SLOT_MAIN_HAND: cursed_weapon,
            SLOT_BODY: cursed_body,
        }

        loadouts = list(
            enumerate_loadouts(
                [self.light, cursed_ring, cursed_weapon, cursed_body, *alternatives],
                pinned,
            )
        )

        self.assertTrue(loadouts)
        self.assertTrue(
            all(
                loadout.item_at(slot) == item
                for loadout in loadouts
                for slot, item in pinned.items()
            )
        )

    def test_cursed_ring_is_pinned_while_free_body_slot_is_optimized(self):
        light = gear("light", 39, equipped_slot="light")
        cursed_ring = gear(
            "cursed-ring", 45, cursed=True, equipped_slot=SLOT_MAIN_RING
        )
        old_body = gear("old-body", 36, equipped_slot=SLOT_BODY)
        better_ring = gear("better-ring", 45)
        better_body = gear("better-body", 36)
        items = [light, cursed_ring, old_body, better_ring, better_body]
        current = Loadout(
            (("light", light), (SLOT_MAIN_RING, cursed_ring), (SLOT_BODY, old_body)),
            "empty",
        )

        result = optimize_loadout(
            items,
            lambda loadout: metrics(
                (100 if "better-ring" in loadout.item_ids else 0)
                + (10 if "better-body" in loadout.item_ids else 0)
            ),
            depth=1,
            current_item_ids=current.item_ids,
        )
        plan = plan_equipment_transactions(
            items,
            current,
            result.best.loadout,
            current_pack_items=0,
            home_scan_complete=True,
        )

        self.assertEqual(result.best.loadout.item_at(SLOT_MAIN_RING), cursed_ring)
        self.assertEqual(result.best.loadout.item_at(SLOT_BODY), better_body)
        self.assertTrue(plan.executable)
        self.assertTrue(plan.actions)
        self.assertFalse(any(blocker.startswith("cursed-equipped:") for blocker in plan.blockers))

    def test_warrior_search_pins_cursed_ring_but_still_upgrades_body(self):
        cursed_ring = gear(
            "cursed-ring", 45, cursed=True, equipped_slot=SLOT_MAIN_RING
        )
        old_body = gear("old-body", 36, equipped_slot=SLOT_BODY)
        better_body = gear("better-body", 36, flags={50})
        # A strictly better free ring: without pinning, the optimizer would
        # prefer it in the *main* ring slot and drop the cursed ring, so the
        # "main ring stays cursed" assertion below genuinely fails if the pin
        # short-circuit in _slot_choices is removed (revert-proof, not a
        # coverage illusion from cursed_ring being the only ring candidate).
        # Its beneficial flag differs from better_body's so the two upgrades do
        # not collapse into one gear-state representative during compression.
        better_ring = gear("better-ring", 45, flags={51})

        loadouts = list(
            enumerate_warrior_loadouts(
                [self.light, cursed_ring, old_body, better_body, better_ring],
                current_item_ids=frozenset(
                    {self.light.id, cursed_ring.id, old_body.id}
                ),
                pinned={SLOT_MAIN_RING: cursed_ring},
            )
        )

        self.assertTrue(loadouts)
        self.assertTrue(
            all(loadout.item_at(SLOT_MAIN_RING) == cursed_ring for loadout in loadouts)
        )
        self.assertTrue(
            any(loadout.item_at(SLOT_BODY) == better_body for loadout in loadouts)
        )
        # The strictly better ring is not discarded: it is optimized into the
        # remaining free sub-ring slot instead of the pinned main-ring slot.
        self.assertTrue(
            any(loadout.item_at(SLOT_SUB_RING) == better_ring for loadout in loadouts)
        )

    def test_pinned_sub_hand_weapon_is_valid_without_main_hand_weapon(self):
        cursed_weapon = gear(
            "cursed-sub-weapon", 23, cursed=True, equipped_slot=SLOT_SUB_HAND
        )

        loadouts = list(
            enumerate_warrior_loadouts(
                [self.light, cursed_weapon],
                current_item_ids=frozenset({self.light.id, cursed_weapon.id}),
                pinned={SLOT_SUB_HAND: cursed_weapon},
            )
        )

        self.assertTrue(loadouts)
        self.assertTrue(
            all(loadout.item_at(SLOT_MAIN_HAND) is None for loadout in loadouts)
        )
        self.assertTrue(
            all(loadout.item_at(SLOT_SUB_HAND) == cursed_weapon for loadout in loadouts)
        )

    def test_cursed_ring_with_no_free_upgrade_produces_ready_noop(self):
        light = gear("light", 39, equipped_slot="light")
        cursed_ring = gear(
            "cursed-ring", 45, cursed=True, equipped_slot=SLOT_MAIN_RING
        )
        sub_ring = gear("sub-ring", 45, equipped_slot="sub_ring")
        items = [light, cursed_ring, sub_ring, gear("better-ring", 45)]
        current = Loadout(
            (
                ("light", light),
                (SLOT_MAIN_RING, cursed_ring),
                ("sub_ring", sub_ring),
            ),
            "empty",
        )

        result = optimize_loadout(
            items,
            lambda loadout: metrics(
                (200 if "sub-ring" in loadout.item_ids else 0)
                + (100 if "better-ring" in loadout.item_ids else 0)
            ),
            depth=1,
            current_item_ids=current.item_ids,
        )
        plan = plan_equipment_transactions(
            items,
            current,
            result.best.loadout,
            current_pack_items=0,
            home_scan_complete=True,
        )

        self.assertEqual(result.best.loadout, current)
        self.assertTrue(plan.executable)
        self.assertEqual(plan.actions, ())

    def test_destruction_is_required_from_fifty(self):
        chaos = gear("chaos", 45, flags={62})
        nether = gear("nether", 40, flags={60})
        telepathy = gear("telepathy", 32, flags={79})
        owned = [self.light, chaos, nether, telepathy]
        earlier = frozenset({
            "free_action", "resist_fire", "resist_conf", "resist_pois",
            "resist_cold", "resist_elec", "resist_acid", "see_invisible",
        })
        blocked = optimize_loadout(
            owned, lambda loadout: metrics(10), depth=50,
            intrinsic_abilities=earlier,
        )
        ready = optimize_loadout(
            owned, lambda loadout: metrics(10), depth=50,
            intrinsic_abilities=earlier, has_destruction=True,
        )
        self.assertIsNone(blocked.best)
        self.assertIsNotNone(ready.best)

    def test_speed_plus_twenty_five_is_required_only_after_ninety(self):
        # Owner 2026-11-28: the +25 row starts at 91F (81F before).
        requirements = required_abilities(80)
        at_eighty = optimize_loadout(
            [self.light],
            lambda loadout: metrics(10, speed=10),
            depth=90,
            intrinsic_abilities=requirements,
            has_destruction=True,
        )
        at_eighty_one = optimize_loadout(
            [self.light],
            lambda loadout: metrics(10, speed=24),
            depth=91,
            intrinsic_abilities=requirements,
            has_destruction=True,
        )
        self.assertIsNotNone(at_eighty.best)
        self.assertIsNone(at_eighty_one.best)

    def test_speed_plus_ten_is_required_from_seventy(self):
        # Supervisor 2026-11-26: 70-80F ask a permanent +10 (70-90F since owner 2026-11-28); 69F
        # asks no speed.
        requirements = required_abilities(80)

        def chosen(depth, speed):
            return optimize_loadout(
                [self.light], lambda loadout: metrics(10, speed=speed), depth=depth,
                intrinsic_abilities=requirements, has_destruction=True).best

        self.assertIsNotNone(chosen(69, 0))
        self.assertIsNone(chosen(70, 9))
        self.assertIsNotNone(chosen(70, 10))
        self.assertIsNone(chosen(80, 9))
        empty = Loadout((), "empty")
        self.assertEqual(divable_depth(empty, intrinsic_abilities=requirements,
                                       has_destruction=True, player_speed=119), 69)
        self.assertEqual(divable_depth(empty, intrinsic_abilities=requirements,
                                       has_destruction=True, player_speed=120), 90)
        unbanded = optimize_loadout(
            [self.light], lambda loadout: metrics(10, speed=9), depth=None,
            intrinsic_abilities=requirements, has_destruction=True)
        self.assertEqual(unbanded.chosen_depth, 69)
        self.assertEqual([(d.band, d.refusal_reason) for d in unbanded.band_decisions[:2]],
                         [(91, "no-set"), (90, "no-set")])

    def test_one_percent_tie_prefers_filling_an_empty_slot(self):
        current = gear("current", 23, equipped_slot=SLOT_MAIN_HAND)
        candidate = gear("candidate", 23)

        def evaluate(loadout):
            return metrics(100.5 if "candidate" in loadout.item_ids else 100.0)

        result = optimize_loadout(
            [self.light, current, candidate],
            evaluate,
            depth=1,
            current_item_ids=frozenset({"light", "current"}),
        )
        self.assertEqual(
            result.best.loadout.item_ids,
            {"light", "current", "candidate"},
        )

    def test_recorded_chain_mail_stays_on_across_visit_reset(self):
        # loadout-report.jsonl 28901-28903: the AC 2 naked set had a 1.4718
        # turn survival estimate and 21.3689 AC100 damage; the AC 16 chain
        # mail set had 1.5322 turns and 20.9214 damage. The existing margin
        # band used to choose nakedness again after the Home withdrawal.
        weapon = gear("weapon", 23, equipped_slot=SLOT_MAIN_HAND)
        home_body = gear("home:523d457d37cb5b14:0", 36)

        def evaluate(loadout):
            if loadout.item_at(SLOT_BODY) is None:
                return metrics(-27.6254, dps=21.3689, survival=1.4718)
            return metrics(-28.1873, dps=20.9214, survival=1.5322)

        first = optimize_loadout(
            (self.light, weapon, home_body), evaluate, depth=1,
            current_item_ids=frozenset({"light", "weapon"}),
        )
        self.assertEqual(first.best.loadout.item_at(SLOT_BODY), home_body)

        worn_body = gear("equipped:523d457d37cb5b14:0", 36,
                         equipped_slot=SLOT_BODY)
        second = optimize_loadout(
            (self.light, weapon, worn_body), evaluate, depth=1,
            current_item_ids=frozenset({"light", "weapon", worn_body.id}),
        )
        self.assertEqual(second.best.loadout.item_at(SLOT_BODY), worn_body)
        actions = plan_equipment_transactions(
            (self.light, weapon, worn_body),
            Loadout((("light", self.light), (SLOT_MAIN_HAND, weapon),
                     (SLOT_BODY, worn_body)), "one_handed"),
            second.best.loadout, current_pack_items=0,
            home_scan_complete=True,
        ).actions
        self.assertFalse(any(
            action.target_slot == SLOT_BODY or action.item_id == worn_body.id
            for action in actions
        ))

    def test_body_requirement_still_selects_better_nonempty_set(self):
        old = gear("old-body", 36, equipped_slot=SLOT_BODY)
        better = gear("better-body", 36)
        result = optimize_loadout(
            (self.light, old, better),
            lambda loadout: metrics(
                120 if loadout.item_at(SLOT_BODY) == better else 100
            ),
            depth=1, current_item_ids=frozenset({"light", old.id}),
        )
        self.assertEqual(result.best.loadout.item_at(SLOT_BODY), better)

    def test_body_requirement_does_not_override_depth_resistance(self):
        chaos = gear("chaos-body", 36, flags=(62,))
        high_ac = gear("high-ac-body", 36)
        result = optimize_loadout(
            (self.light, chaos, high_ac),
            lambda loadout: metrics(
                120 if loadout.item_at(SLOT_BODY) == high_ac else 100
            ),
            depth=31,
            intrinsic_abilities=required_abilities(31) - {"resist_chaos"},
            current_item_ids=frozenset({"light"}),
        )
        self.assertEqual(result.best.loadout.item_at(SLOT_BODY), chaos)

    def test_body_requirement_falls_back_when_no_body_candidate_passes_depth_gate(self):
        body = gear("body", 36)
        chaos = gear("chaos-ring", 45, flags=(62,))
        body_set = Loadout((("light", self.light), (SLOT_BODY, body)), "empty")
        naked_set = Loadout((("light", self.light), (SLOT_MAIN_RING, chaos)), "empty")
        result = optimize_loadout(
            (self.light, body, chaos), lambda loadout: metrics(100),
            depth=31, candidate_loadouts=(body_set, naked_set),
            require_body=True,
            intrinsic_abilities=required_abilities(31) - {"resist_chaos"},
        )
        self.assertFalse(result.timed_out)
        self.assertEqual(result.best.loadout, naked_set)
        self.assertEqual(result.combinations_evaluated, 1)

    def test_body_requirement_rejects_naked_set_when_body_passes_depth_gate(self):
        body = gear("body", 36)
        chaos = gear("chaos-ring", 45, flags=(62,))
        body_set = Loadout(
            (("light", self.light), (SLOT_BODY, body),
             (SLOT_MAIN_RING, chaos)), "empty",
        )
        naked_set = Loadout((("light", self.light), (SLOT_MAIN_RING, chaos)), "empty")
        result = optimize_loadout(
            (self.light, body, chaos),
            lambda loadout: metrics(200 if loadout == naked_set else 100),
            depth=31, candidate_loadouts=(naked_set, body_set),
            require_body=True,
            intrinsic_abilities=required_abilities(31) - {"resist_chaos"},
        )
        self.assertEqual(result.best.loadout, body_set)
        self.assertEqual(result.combinations_evaluated, 1)
        self.assertEqual(result.invalid_combinations, 1)

    def test_unknown_or_cursed_body_does_not_create_requirement(self):
        unknown = gear("unknown-body", 36, known=False)
        cursed = gear("cursed-body", 36, cursed=True)
        result = optimize_loadout(
            (self.light, unknown, cursed), lambda loadout: metrics(100),
            depth=1, current_item_ids=frozenset({"light"}),
        )
        self.assertIsNotNone(result.best)
        self.assertIsNone(result.best.loadout.item_at(SLOT_BODY))

    def test_one_percent_band_still_keeps_equally_full_current_loadout(self):
        current = gear("current", 23, equipped_slot=SLOT_MAIN_HAND)
        candidate = gear("candidate", 23)
        worn = Loadout((("light", self.light), (SLOT_MAIN_HAND, current)), "empty")
        replacement = Loadout(
            (("light", self.light), (SLOT_MAIN_HAND, candidate)),
            "empty",
        )

        result = optimize_loadout(
            (self.light, current, candidate),
            lambda loadout: metrics(
                100.5 if loadout.item_ids == replacement.item_ids else 100.0
            ),
            depth=1,
            current_item_ids=worn.item_ids,
            candidate_loadouts=(worn, replacement),
        )

        self.assertEqual(result.best.loadout.item_ids, worn.item_ids)

    def test_feanorian_lamp_replaces_current_lantern_after_search_compression(self):
        lantern = gear(
            "lantern", TVAL_LITE,
            equipped_slot="light", sval=SV_LITE_LANTERN,
        )
        feanorian = gear("feanorian", TVAL_LITE, sval=SV_LITE_FEANOR)
        candidates = enumerate_warrior_loadouts(
            (lantern, feanorian),
            current_item_ids=frozenset({lantern.id}),
            require_light=True,
        )

        result = optimize_loadout(
            (lantern, feanorian),
            lambda loadout: metrics(10),
            depth=18,
            current_item_ids=frozenset({lantern.id}),
            candidate_loadouts=candidates,
        )

        self.assertEqual(result.best.loadout.item_at("light"), feanorian)

    def test_more_than_one_percent_replaces_current_loadout(self):
        current = gear("current", 23, equipped_slot=SLOT_MAIN_HAND)
        candidate = gear("candidate", 23)

        def evaluate(loadout):
            return metrics(102.0 if "candidate" in loadout.item_ids else 100.0)

        result = optimize_loadout(
            [self.light, current, candidate],
            evaluate,
            depth=1,
            current_item_ids=frozenset({"light", "current"}),
        )
        self.assertIn("candidate", result.best.loadout.item_ids)

    def test_finite_combat_margin_replaces_negative_infinity(self):
        empty = gear("empty", 39)
        weapon = gear("weapon", 23)

        result = optimize_loadout(
            [empty, weapon],
            lambda loadout: metrics(
                1 if "weapon" in loadout.item_ids else -float("inf")
            ),
            depth=1,
        )

        self.assertIn("weapon", result.best.loadout.item_ids)

    def test_best_selection_does_not_claim_a_disposal_proof(self):
        weak = gear("weak", 23)
        strong = gear("strong", 23)

        def evaluate(loadout):
            if "strong" in loadout.item_ids:
                return metrics(20, traits={"resist_fire"})
            if "weak" in loadout.item_ids:
                return metrics(10)
            return metrics(1)

        result = optimize_loadout([self.light, weak, strong], evaluate, depth=1)
        self.assertEqual(result.dominated_item_ids, frozenset())

    def test_timeout_returns_no_partial_best(self):
        result = optimize_loadout(
            [self.light], lambda loadout: metrics(1), depth=1, timeout_seconds=0
        )
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.best)

    def test_static_requirements_skip_expensive_evaluation(self):
        calls = 0

        def evaluate(loadout):
            nonlocal calls
            calls += 1
            return metrics(1)

        result = optimize_loadout([self.light], evaluate, depth=1)

        self.assertFalse(result.timed_out)
        self.assertEqual(result.combinations_considered, 2)
        self.assertEqual(result.invalid_combinations, 1)
        self.assertEqual(calls, 1)


class OwnedEquipmentCatalogTest(unittest.TestCase):
    @staticmethod
    def _home_item(letter, name="sword"):
        return StoreItem(
            letter=letter,
            name=name,
            count=1,
            tval=23,
            sval=1,
            price=0,
            known=True,
            fully_known=True,
            is_equipment=True,
        )

    def _full_page(self, name):
        return [
            self._home_item(chr(ord("a") + index), f"{name}-{index}")
            for index in range(12)
        ]

    def test_keeps_identical_physical_home_items(self):
        catalog = OwnedEquipmentCatalog()
        catalog.observe_home_page(
            [self._home_item("a"), self._home_item("b")]
        )
        self.assertEqual(len(catalog.items), 2)
        self.assertEqual(len({item.id for item in catalog.items}), 2)

    def test_changed_page_replaces_staging_after_mid_scan_deposit(self):
        catalog = OwnedEquipmentCatalog()
        page = [self._home_item(letter, f"item-{letter}") for letter in "abc"]
        deposited = InventoryItem(
            slot="q",
            name="deposited flail",
            count=1,
            tval=23,
            sval=4,
            aware=True,
            known=True,
            fully_known=False,
            is_equipment=True,
        )

        catalog.observe_home_page(page, allow_wrap=False)
        catalog.record_home_deposit(deposited, intent=(817419, "q"))
        changed_page = [*page, self._home_item("d", "deposited flail")]
        catalog.observe_home_page(changed_page, allow_wrap=False)

        self.assertEqual(len(catalog.items), 4)
        self.assertEqual(len(catalog._home), 4)

    def test_wrap_rebuilds_exact_final_staged_pages_after_mutation(self):
        catalog = OwnedEquipmentCatalog()
        first = [self._home_item(letter, f"first-{letter}") for letter in "abc"]
        second = [self._home_item(letter, f"second-{letter}") for letter in "abc"]
        deposited = InventoryItem(
            slot="q",
            name="deposited flail",
            count=1,
            tval=23,
            sval=4,
            aware=True,
            known=True,
            fully_known=False,
            is_equipment=True,
        )

        catalog.observe_home_page(first, allow_wrap=False)
        catalog.record_home_deposit(deposited, intent=(817420, "q"))
        changed_first = [*first, self._home_item("d", "deposited flail")]
        catalog.observe_home_page(changed_first, allow_wrap=False)
        catalog.observe_home_page(second, allow_wrap=True)
        self.assertTrue(catalog.observe_home_page(changed_first, allow_wrap=True))

        self.assertEqual(
            [owned.item.name for owned in catalog.items],
            [*(item.name for item in changed_first), *(item.name for item in second)],
        )
        self.assertEqual(sum(catalog._home_occurrences.values()), 7)
        self.assertEqual(catalog._home_scan_staging, {})

    def test_wrap_rebuild_preserves_real_identical_duplicates(self):
        catalog = OwnedEquipmentCatalog()
        page = [self._home_item("a"), self._home_item("b")]

        catalog.observe_home_page(page, allow_wrap=False)
        self.assertTrue(catalog.observe_home_page(page, allow_wrap=True))

        self.assertEqual(len(catalog._home), 2)
        signature = next(iter(catalog._home_occurrences))
        self.assertEqual(catalog._home_occurrences[signature], 2)

    def test_home_scan_completes_only_when_a_page_repeats(self):
        catalog = OwnedEquipmentCatalog()
        first = self._full_page("sword")
        second = self._full_page("armour")
        self.assertFalse(catalog.observe_home_page(first))
        self.assertFalse(catalog.observe_home_page(second))
        self.assertTrue(catalog.observe_home_page(first))
        self.assertTrue(catalog.home_scan_complete)

    def test_completed_home_scan_ignores_changed_page_observations(self):
        catalog = OwnedEquipmentCatalog()
        first = self._full_page("sword")
        second = self._full_page("armour")
        catalog.observe_home_page(first)
        catalog.observe_home_page(second)
        catalog.observe_home_page(first)
        home_size = len(catalog._home)
        seen_pages = catalog._home_seen_pages.copy()
        occurrences = catalog._home_occurrences.copy()

        self.assertTrue(catalog.observe_home_page(second[:-1]))

        self.assertTrue(catalog.home_scan_complete)
        self.assertEqual(len(catalog._home), home_size)
        self.assertEqual(catalog._home_seen_pages, seen_pages)
        self.assertEqual(catalog._home_occurrences, occurrences)

    def test_single_short_home_page_requires_confirmed_wrap(self):
        catalog = OwnedEquipmentCatalog()
        page = [
            self._home_item(chr(ord("a") + index), f"item-{index}")
            for index in range(10)
        ]

        self.assertFalse(catalog.observe_home_page(page, allow_wrap=False))
        self.assertFalse(catalog.home_scan_complete)
        self.assertTrue(catalog.observe_home_page(page, allow_wrap=True))
        self.assertTrue(catalog.home_scan_complete)

    def test_short_last_page_after_invalidation_is_not_a_complete_home(self):
        catalog = OwnedEquipmentCatalog()
        first = self._full_page("first-page")
        last = [
            self._home_item(chr(ord("a") + index), f"last-page-{index}")
            for index in range(3)
        ]
        catalog.observe_home_page(first)
        catalog.observe_home_page(last)
        catalog.observe_home_page(first, allow_wrap=True)
        catalog.invalidate_home()

        self.assertFalse(catalog.observe_home_page(last, allow_wrap=False))
        self.assertFalse(catalog.home_scan_complete)
        self.assertEqual(
            [owned.item.name for owned in catalog.items],
            [f"last-page-{index}" for index in range(3)],
        )

    def test_empty_home_scan_completes_immediately(self):
        catalog = OwnedEquipmentCatalog()

        self.assertTrue(catalog.observe_home_page([], allow_wrap=False))
        self.assertTrue(catalog.home_scan_complete)

    def test_repeated_snapshot_does_not_complete_without_page_advance(self):
        catalog = OwnedEquipmentCatalog()
        page = self._full_page("sword")

        self.assertFalse(catalog.observe_home_page(page, allow_wrap=False))
        self.assertFalse(catalog.observe_home_page(page, allow_wrap=False))
        self.assertFalse(catalog.home_scan_complete)
        self.assertTrue(catalog.observe_home_page(page, allow_wrap=True))

    def test_equipment_identity_is_not_shifted_by_preceding_consumable(self):
        catalog = OwnedEquipmentCatalog()
        consumable = StoreItem(
            letter="a", count=1, tval=70, sval=1, price=10, name="ration",
            is_equipment=False,
        )
        sword = self._home_item("b", "sword")

        catalog.observe_home_page([consumable, sword])

        self.assertEqual(len(catalog.items), 1)
        self.assertEqual(catalog.items[0].item.name, "sword")

    def test_non_equipment_pages_do_not_hide_later_weapon_pages(self):
        ammunition_page = [
            StoreItem(
                letter=chr(ord("a") + index),
                name=f"arrows-{index}",
                count=20,
                tval=TVAL_ARROW,
                sval=1,
                price=0,
                known=True,
                fully_known=True,
                is_equipment=True,
            ) for index in range(12)
        ]
        consumable_page = [
            StoreItem(
                letter=chr(ord("a") + index),
                name=f"healing potion-{index}",
                count=2,
                tval=75,
                sval=1,
                price=0,
                known=True,
                fully_known=True,
                is_equipment=False,
            ) for index in range(12)
        ]
        weapon_page = self._full_page("extra attacks trident")
        catalog = OwnedEquipmentCatalog()

        self.assertFalse(catalog.observe_home_page(ammunition_page))
        self.assertFalse(catalog.observe_home_page(consumable_page))
        self.assertFalse(catalog.observe_home_page(weapon_page))
        self.assertTrue(catalog.observe_home_page(ammunition_page))

        self.assertTrue(catalog.home_scan_complete)
        self.assertEqual(
            [owned.item.name for owned in catalog.items],
            [f"extra attacks trident-{index}" for index in range(12)],
        )

    def test_invalidation_discards_stale_home_scan(self):
        catalog = OwnedEquipmentCatalog()
        page = [self._home_item("a")]
        catalog.observe_home_page(page)
        catalog.observe_home_page(page)
        catalog.invalidate_home()
        self.assertFalse(catalog.home_scan_complete)
        self.assertEqual(catalog.items, ())

    def test_deposit_increment_preserves_complete_scan_and_is_idempotent(self):
        catalog = OwnedEquipmentCatalog()
        page = [self._home_item("a", "home sword")]
        catalog.observe_home_page(page)
        catalog.observe_home_page(page)
        deposited = InventoryItem(
            slot="q",
            name="deposited flail",
            count=1,
            tval=23,
            sval=4,
            aware=True,
            known=True,
            fully_known=False,
            is_equipment=True,
        )

        catalog.record_home_deposit(deposited, intent=(817417, "q"))
        catalog.record_home_deposit(deposited, intent=(817417, "q"))

        self.assertTrue(catalog.home_scan_complete)
        self.assertEqual(
            [owned.item.name for owned in catalog.items],
            ["home sword", "deposited flail"],
        )

    def test_withdrawal_increment_preserves_complete_scan_and_removes_one(self):
        catalog = OwnedEquipmentCatalog()
        first = self._home_item("a", "matching sword")
        second = self._home_item("b", "matching sword")
        page = [first, second]
        catalog.observe_home_page(page)
        catalog.observe_home_page(page)

        catalog.record_home_withdrawal(first, intent=(817418, "a"))

        self.assertTrue(catalog.home_scan_complete)
        self.assertEqual(len(catalog.items), 1)
        signature = next(iter(catalog._home_occurrences))
        self.assertEqual(catalog._home_occurrences[signature], 1)
        self.assertTrue(catalog.items[0].id.endswith(":0"))

    def test_withdrawal_increment_is_idempotent(self):
        catalog = OwnedEquipmentCatalog()
        first = self._home_item("a", "matching sword")
        second = self._home_item("b", "matching sword")
        page = [first, second]
        catalog.observe_home_page(page)
        catalog.observe_home_page(page)

        catalog.record_home_withdrawal(first, intent=(817418, "a"))
        catalog.record_home_withdrawal(first, intent=(817418, "a"))

        self.assertEqual(len(catalog.items), 1)

    def test_home_ammunition_follows_scans_and_commanded_moves(self):
        # n1-c life-184 2026-11-09: the launcher ranking's Home rounds live
        # with the Home launchers, so a Home command moves them, never drops
        # them (tests/test_n1c_184_launcher_swap_1109_recorded.py).
        def arrows(count):
            return InventoryItem(slot="p", name="矢 (1d4) (+0,+0)", count=count,
                                 tval=17, sval=1, aware=True, known=True,
                                 fully_known=True, is_equipment=True)

        catalog = OwnedEquipmentCatalog()
        crossbow = self._home_item("a", "crossbow")
        catalog.complete_home_scan([crossbow])
        self.assertEqual(catalog.home_ammunition, ())

        catalog.record_home_deposit(arrows(55), intent=(1, "p", 55), quantity=55)
        catalog.record_home_deposit(arrows(55), intent=(1, "p", 55), quantity=55)
        self.assertEqual([item.count for item in catalog.home_ammunition], [55])
        self.assertEqual([owned.item.name for owned in catalog.items], ["crossbow"])

        catalog.record_home_withdrawal(arrows(30), intent=(2, "p", 0, 18), quantity=18)
        self.assertEqual([item.count for item in catalog.home_ammunition], [37])
        catalog.record_home_withdrawal(arrows(37), intent=(3, "p", 18, 37), quantity=37)
        self.assertEqual(catalog.home_ammunition, ())

        catalog.complete_home_scan([crossbow, arrows(17)])
        self.assertEqual([item.count for item in catalog.home_ammunition], [17])
        catalog.invalidate_home()
        self.assertEqual(catalog.home_ammunition, ())

    def test_refresh_carried_preserves_equipped_slot(self):
        catalog = OwnedEquipmentCatalog()
        worn = InventoryItem(
            slot="main_hand",
            name="sword",
            count=1,
            tval=23,
            sval=1,
            aware=True,
            known=True,
            fully_known=True,
            is_equipment=True,
        )
        catalog.refresh_carried([], [worn])
        self.assertEqual(catalog.items[0].equipped_slot, "main_hand")

    def test_verified_dot_inscription_makes_random_teleport_legal(self):
        mask = InventoryItem(
            slot="a",
            name="Terror Mask {.}",
            count=1,
            tval=TVAL_HELM,
            sval=5,
            aware=True,
            known=True,
            fully_known=True,
            is_equipment=True,
            is_artifact=True,
            known_flags=frozenset({TR_TELEPORT}),
        )
        catalog = OwnedEquipmentCatalog()
        catalog.refresh_carried([mask], [])

        self.assertTrue(random_teleport_is_suppressed(mask))
        self.assertTrue(catalog.items[0].random_teleport_suppressed)
        self.assertTrue(catalog.items[0].exploration_legal)

    def test_dot_inscription_suppresses_hidden_random_teleport(self):
        weapon = InventoryItem(
            slot="a",
            name="Animal-Slayer Glaive {.}",
            count=1,
            tval=23,
            sval=1,
            aware=True,
            known=True,
            fully_known=False,
            is_equipment=True,
            is_ego=True,
            known_flags=frozenset(),
        )
        self.assertTrue(random_teleport_is_suppressed(weapon))

    def test_period_outside_inscription_does_not_suppress_random_teleport(self):
        mask = InventoryItem(
            slot="a", name="Terror.Mask {special}", count=1,
            tval=TVAL_HELM, sval=5, aware=True, known=True,
            fully_known=True, is_equipment=True, is_artifact=True,
            known_flags=frozenset({TR_TELEPORT}),
        )
        self.assertFalse(random_teleport_is_suppressed(mask))

    def test_verified_home_inscription_is_also_legal(self):
        mask = StoreItem(
            letter="a", name="Terror Mask {special;.}", count=1,
            tval=TVAL_HELM, sval=5, price=0, known=True, fully_known=True,
            is_equipment=True, is_artifact=True,
            known_flags=frozenset({TR_TELEPORT}),
        )
        catalog = OwnedEquipmentCatalog()
        catalog.observe_home_page([mask])

        self.assertTrue(catalog.items[0].random_teleport_suppressed)
        self.assertTrue(catalog.items[0].exploration_legal)

    def test_refresh_carried_keeps_light_identity_when_fuel_name_changes(self):
        catalog = OwnedEquipmentCatalog()

        def lantern(fuel):
            return InventoryItem(
                slot="light",
                name=f"Brass Lantern ({fuel} turns of light)",
                count=1,
                tval=TVAL_LITE,
                sval=SV_LITE_LANTERN,
                aware=True,
                known=True,
                fully_known=True,
                is_equipment=True,
                fuel=fuel,
                known_flags=frozenset({86, 122, 127}),
            )

        catalog.refresh_carried([], [lantern(8004)])
        first_id = catalog.items[0].id
        catalog.refresh_carried([], [lantern(8003)])

        self.assertEqual(catalog.items[0].id, first_id)

    def test_ammunition_is_not_owned_loadout_equipment(self):
        arrow = StoreItem(
            letter="a",
            name="cursed arrow",
            count=1,
            tval=TVAL_ARROW,
            sval=1,
            price=0,
            known=False,
            fully_known=False,
            is_equipment=True,
            pseudo_feeling="cursed",
        )
        catalog = OwnedEquipmentCatalog()

        catalog.observe_home_page([arrow])

        self.assertEqual(catalog.items, ())

if __name__ == "__main__":
    unittest.main()
