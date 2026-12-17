"""The finale's INT line at 18/120 (coordinator 2026-12-16, finale-int-gate-1216).

The owner's 18/150 (2026-11-21 「成功率95%まで」, a hard gate 2026-11-24 「加速+25 知力18/150 耐久18/200
閃光轟音時間以外の耐性を必須とする。それ以降は加点式。」) held n1-c life-239 12 hours and n1-e life-012
19 hours at 95F with every other gate met.  In-game decisions are the coordinator's since
2026-12-15: the gate is 18/120 (displayed 138; the powered Rockets 85% for a Lv50 ちからじまん
Magic-Eater, 94% at 18/150, cmd-magiceat.cpp:482-496), and above it ``finale_score`` alone orders
the sets (5% per percent of success short of 100).

DECLARED CONSTRUCTED: the catalog items (one light, rings carrying the gates each test names) and
the evaluator's metrics (the INT, the Rockets' success, HP and speed each case states).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from types import SimpleNamespace

from hengbot import angband_finale, life_records
from hengbot.equipment_optimizer import (
    FINALE_INT_GATE_SUSTAINED, FINALE_INT_MINIMUM_SUSTAINED, FINALE_REQUIRED_RESISTANCES,
    SLOT_MAIN_RING,
    EvaluatedLoadout, FinaleReading, Loadout, LoadoutMetrics, OwnedEquipment,
    finale_conditions_met, finale_elements, finale_missing, finale_score, optimize_loadout,
)
from hengbot.model import InventoryItem

TR_TELEPATHY, TR_RES_CURSE, TR_RES_BLIND, TR_SUST_INT = 79, 148, 56, 33
# Every gate but the stats and the speed (the metrics carry those), and sustain INT: the 18/120
# line holds with it only since the coordinator's 2026-12-17 (test_finale_int_drain_1217).
GATES = (frozenset({TR_RES_CURSE, TR_TELEPATHY, TR_RES_BLIND, TR_SUST_INT})
         | FINALE_REQUIRED_RESISTANCES)


def gear(item_id, flags=()):
    item = InventoryItem(slot=item_id, name=item_id, count=1, tval=45, sval=1, aware=True,
                         known=True, fully_known=True, is_equipment=True, pval=0,
                         known_flags=frozenset(flags))
    return OwnedEquipment(item_id, item, "home")


def metrics(*, intelligence, success, hp=1150, speed=135, constitution=218):
    return LoadoutMetrics(expected_dps=10, survival_turns=10, combat_margin=10,
                          player_speed=speed, finale_power_success=success,
                          finale_reading=FinaleReading(hp, intelligence, constitution))


class FinaleIntGateTest(unittest.TestCase):
    def setUp(self):
        self.light = gear("light")

    def entry(self, ring, score):
        return EvaluatedLoadout(Loadout((("light", self.light), (SLOT_MAIN_RING, ring)), "empty"),
                                score)

    def best(self, cases):
        """The finale search's choice among one-ring sets (``cases``: ring, metrics)."""
        rings = tuple(ring for ring, _ in cases)
        by_ring = {ring.id: score for ring, score in cases}
        result = optimize_loadout(
            (self.light, *rings), lambda loadout: by_ring[loadout.item_at(SLOT_MAIN_RING).id],
            depth=1, finale=True,
            candidate_loadouts=tuple(self.entry(ring, None).loadout for ring in rings))
        return result.best

    def test_the_line(self):
        self.assertEqual(FINALE_INT_MINIMUM_SUSTAINED, 138)
        self.assertEqual(FINALE_INT_GATE_SUSTAINED, "finale_int_18/120")

    def test_a_set_between_18_120_and_18_149_makes_the_finale_ready(self):
        """The only set meeting every other gate has INT 18/130 (Rockets 88%); a sharper one
        misses telepathy.  On the owner's 18/150 line no owned set was ready (n1-c life-239's
        twelve hours); now the 18/130 set is chosen and nothing is missing."""
        steady = gear("steady", GATES)
        sharp = gear("sharp", GATES - {TR_TELEPATHY})
        best = self.best(((steady, metrics(intelligence=148, success=88)),
                          (sharp, metrics(intelligence=200, success=97))))
        self.assertEqual(best.loadout.item_at(SLOT_MAIN_RING).id, "steady")
        self.assertEqual(finale_missing(best), ())
        self.assertTrue(finale_conditions_met(best))

    def test_an_18_150_set_with_like_hp_and_speed_is_still_chosen(self):
        """Above the line the score decides: at like HP and speed the 18/150 set (94%: 0.70) beats
        the 18/120 one (85%: 0.25), even with 5% more HP on the latter."""
        clever = gear("clever", GATES)
        plain = gear("plain", GATES)
        cases = ((clever, metrics(intelligence=168, success=94, hp=1100)),
                 (plain, metrics(intelligence=138, success=85, hp=1155)))
        for order in (cases, cases[::-1]):
            with self.subTest(first=order[0][0].id):
                self.assertEqual(self.best(order).loadout.item_at(SLOT_MAIN_RING).id, "clever")

    def test_just_below_18_120_is_refused(self):
        """INT 18/119 (137) misses the gate by name, and the finale is not ready."""
        low = self.entry(gear("low", GATES), metrics(intelligence=137, success=85))
        self.assertEqual(finale_missing(low), (FINALE_INT_GATE_SUSTAINED,))
        self.assertFalse(finale_conditions_met(low))
        at = self.entry(gear("at", GATES), metrics(intelligence=138, success=85))
        self.assertEqual(finale_missing(at), ())

    def test_the_chosen_sets_figures_are_recorded(self):
        """Record only: the report's ``best`` and the heartbeat's ``finale_owned_best`` carry the
        owned set's INT, Rockets' success and score (``finale_figures``)."""
        from hengbot.equipment_optimizer import finale_figures
        chosen = self.entry(gear("chosen", GATES), metrics(intelligence=148, success=88))
        score = finale_score(1150, 135, finale_elements(chosen.loadout.flags), 88)
        figures = finale_figures(chosen)
        self.assertEqual(figures, {"int": 148, "rockets": 88, "score": round(score, 1)})
        policy = SimpleNamespace()
        setattr(policy, angband_finale.MEMORY, SimpleNamespace(owned_best=chosen))
        self.assertEqual(angband_finale._owned_figures(policy), figures)
        getattr(policy, angband_finale.MEMORY).report = {
            "equipment_owned": {"missing": [], "ready": True, "judged": "owned-search",
                                "best": figures}}
        self.assertEqual(life_records.finale_owned_best(policy), figures)
        self.assertIsNone(finale_figures(EvaluatedLoadout(chosen.loadout, LoadoutMetrics(
            expected_dps=1, survival_turns=1, combat_margin=1))))


class FinaleWaitMetricTest(unittest.TestCase):
    """The metric the line should move (DECISIONS.md, deep_metrics:): the hours from the life's
    first Angband 95F+ arrival to its first Angband 99F+ arrival (scripts/deep_metrics.py)."""

    def test_the_wait_from_95f_to_99f(self):
        import contextlib
        import importlib.util
        import io
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("deep_metrics",
                                                      root / "scripts" / "deep_metrics.py")
        deep_metrics = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deep_metrics)
        common = {"dg": 1, "lv": 50, "hp": 1150, "mhp": 1150, "sp": 25, "cs": 25, "b": "bot-new",
                  "lt": 0, "dec": 10, "k": 0, "pk": 0, "esc": {}, "end": "recall", "lr": "recall"}
        w0 = 1_800_000_000
        lines = [{**common, "t": 1, "w": w0 - 600, "d": 94},
                 {**common, "t": 2, "w": w0, "d": 95},
                 {**common, "t": 3, "w": w0 + 3600, "d": 95},
                 {**common, "t": 4, "w": w0 + 3 * 3600, "d": 99},
                 {**common, "t": 5, "w": w0 + 4 * 3600, "d": 100}]
        with TemporaryDirectory() as scratch:
            path = Path(scratch) / "n1-c" / "life-240" / "jsonlog" / "arrivals.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                deep_metrics.main([str(path), "--min-depth", "95", "--max-depth", "100", "--json"])
        row = json.loads(output.getvalue())["groups"]["all"]["metrics"][
            "finale wait hours 95F->99F (median)"]
        self.assertEqual(row["value"], 3.0)
        self.assertTrue(row["small"])


if __name__ == "__main__":
    unittest.main()
