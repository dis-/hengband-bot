"""Quest 25 on n1-b life-423 (2026-11-29 12:31-12:42): admitted short of Healing, then recalled at full HP.

The chain (Klackon Magic-Eater CL40, HP 722, permanent speed +4, gold 15729):

 * 12:31:53 decision 66735, the Outpost visit's ``fixedquest:request`` '9q\\x1b': accepted on the
   always-hasted row (HP 500) with its five Healing potions lowered to two by
   ``required_force.over_match`` (HP 722 >= 700, 765 >= 400 per 10 game turns):
   ``"heal_potions": {"measured": 4, "required": 2}``.  The Home held three *Healing* (not counted
   for the entry) and the visit never opened the Black Market.
 * 12:33:27 one Healing potion at HP 495/722 (the Spectral tyrannosaurus), 12:42:41 one at HP
   442/722 on phase 2's look-out shooting the pen; the next decision 71941 (turn 5437704, HP
   722/722) ``quest25:restock-recall`` 'rl' -- two left, the floor, spent by this quest -- and the
   quest failed (quest-attempts ``failed``, ``failed-done``).  A character admitted with the floor's
   two plus two had two drinks for the whole quest.

The rule (2026-11-29, supervisor; narrows the 2026-11-27 over-match for Quest 25): the entry and
the exit are one budget, ``required_force.healing_budget`` {"floor": 2, "drinks": 3}: every row
asks ``floor + drinks`` (quest_entry_supply ``budget_entry``, checked at load), and phase 2's leave
reads the budget's floor (quest25_battle_hall ``healing_spent``).

Recorded: tests/fixtures/n1b-423-q25-heal-budget-1129/
(tests/extract_n1b_423_q25_heal_budget_1129_fixture.py): the town-arrival checkpoint with the
visit's first 36 journal rows, and the 23 Quest 25 boards of decisions 71919-71941 with their
recorded keys.  Both are decided through the public ``choose_key``, each recorded key confirmed as
posted.  The restored policy's strategies are the pickled ones; each case sets the files' current
strategies (or the constructed pre-fix one).

DECLARED CONSTRUCTED: the pre-fix strategy (``_pre_fix``: QUEST_25 with its 2026-11-27 over-match
and no healing budget); the battle record of phase 2 (``_RECORD``: n1-b 423's own was rotated off
the server; the phases before phase 2 end on the kills of n1-a 528's phase-2 record), the floor's
entry count (the first Quest 25 board's, turn 5400314: 4) and, for the budget case, one more
Healing potion on every board (entered with the budget's five, two drunk).
DECLARED PARTIAL STATE: the Magic-Eater device lists are the arrival checkpoint's (eleven minutes
earlier); the replayed keys before 71935 differ from the recorded ones (recharge rests and list
reads), and the decisions pinned read the phase, the look-outs and the pack's potions.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import dataclasses
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import quest25_battle as battle, quest_entry_supply, quest_force_rows
from hengbot.model import SV_POTION_HEALING, STORE_BLACK, TVAL_POTION, parse_snapshot
from hengbot.quest_strategies import load_quest_strategies
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-q25-heal-budget-1129"
STRATEGIES = load_quest_strategies(Path(__file__).resolve().parents[1] / "strategy" / "quests")
RESTOCK = json.loads(lzma.decompress((FIXTURE / "restock.json.xz").read_bytes()))
REQUEST_ROW = 35
RESTOCK_REASON = "quest25:restock-recall"
FLOOR = (0, 48, 25)
_RECORD = {"version": 1, "floor": list(FLOOR), "turn": RESTOCK["boards"][0]["turn"], "board": None,
           "battle": {"phase": battle.PHASE_NAMES.index("ipsissimus"),
                      "kills": {"dict": [[466, 1], [665, 15], [623, 1], [705, 1], [508, 2], [739, 1]]}}}


def _pre_fix() -> dict:
    """DECLARED CONSTRUCTED: the strategies with QUEST_25 as it was before 2026-11-29."""
    profile = STRATEGIES[25]
    force = {k: v for k, v in profile.required_force.items() if k != quest_entry_supply.BUDGET}
    force[quest_force_rows.OVER_MATCH] = {"min_hp": 700, "min_expected_dps": 400, "heal_potions": 2}
    return {**STRATEGIES, 25: dataclasses.replace(profile, required_force=force)}


def _with_healing(raw: dict, extra: int) -> dict:
    raw = copy.deepcopy(raw)
    for item in raw["inventory"]:
        if item["tval"] == TVAL_POTION and item["sval"] == SV_POTION_HEALING:
            item["count"] += extra
    return raw


class _Recorded(unittest.TestCase):

    def policy(self, strategies):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy, _journal, rows = load(FIXTURE, Path(scratch.name))
        self.addCleanup(lambda: policy._home_disposal.history_path.unlink(missing_ok=True))
        policy._quest_strategies = strategies
        return policy, rows


class TheRecordingTest(unittest.TestCase):

    def test_entered_with_four_and_recalled_at_full_hp_with_two(self):
        self.assertEqual(RESTOCK["entry"], {"turn": 5400314, "healing": 4})
        last = RESTOCK["recorded"][-1]
        self.assertEqual((last["sequence"], last["turn"], last["reason"], last["key"], last["hp"]),
                         (71941, 5437704, RESTOCK_REASON, "rl", 722))
        self.assertEqual(RESTOCK["recorded"][-2]["reason"], "quest-strategy:heal")
        self.assertEqual([row["event"] for row in RESTOCK["attempts"]],
                         ["taken", "entered", "failed", "left", "failed-done"])


class EntryTest(_Recorded):
    """(a) The visit that took Quest 25 short of the budget."""

    def test_before_the_fix_the_visit_takes_the_quest_with_four(self):
        policy, rows = self.policy(_pre_fix())
        for recorded, supply in rows:
            key = policy.choose_key(supply())
            self.assertEqual((key, policy.last_reason), (recorded["key"], recorded["reason"]), recorded["row"])
            policy.confirm_key_posted(recorded["key"])
        self.assertEqual(rows[REQUEST_ROW][0]["reason"], "fixedquest:request")
        self.assertEqual(policy._fixed_quest_readiness["strategy_force"]["heal_potions"],
                         {"measured": 4, "required": 2})

    def test_the_budget_holds_the_quest_and_sends_the_visit_for_healing(self):
        policy, rows = self.policy(STRATEGIES)
        entry = quest_entry_supply.budget_entry(STRATEGIES[25].required_force)
        decided = []
        for recorded, supply in rows[:3]:
            board = supply()
            decided.append((policy.choose_key(board), policy.last_reason))
            policy.confirm_key_posted(recorded["key"])
        self.assertEqual(decided[:2], [(row["key"], row["reason"]) for row, _supply in rows[:2]])
        # Row 2 was the Home withdrawal of the quest's optional carry; the quest is no longer the
        # visit's next errand.
        self.assertNotEqual(decided[2][1], rows[2][0]["reason"])
        readiness = policy._fixed_quest_readiness
        self.assertFalse(readiness["verdict"])
        self.assertEqual(readiness["strategy_force"]["heal_potions"], {"measured": 4, "required": entry})
        self.assertEqual(readiness["strategy_force"]["failed"], ["heal_potions"])
        carry = policy._carry_procurement_strategy(board)
        self.assertEqual((carry.quest_id, carry.required_force["heal_potions"]), (25, entry))
        # The visit's quest-healing errand (policy_town ``_town_need_candidates``).  The Black Market
        # is not among its stores: its shelf, seen at turn 5342515 with no Healing potion and no
        # restock since, proves that stop fruitless (``_shelf_evidence_skips_need``).
        stores = {need.store_type for need in policy._town_need_candidates(board)
                  if need.category == "quest-healing"}
        self.assertTrue(stores)
        self.assertNotIn(STORE_BLACK, stores)
        self.assertTrue(all(reason != "fixedquest:request" for _key, reason in decided))


class RestockTest(_Recorded):
    """(b) Phase 2's restock board, read with the entry the budget asks."""

    def drive(self, extra: int, entered: int) -> dict:
        policy, _rows = self.policy(STRATEGIES)
        Path(policy._q25_battle_record_path).write_text(json.dumps(_RECORD), encoding="utf-8")
        policy._q25_battle_record_read = False
        setattr(policy, quest_entry_supply.STATE, (FLOOR, {quest_entry_supply.HEALING: entered}))
        answers = {}
        for raw, recorded in zip(RESTOCK["boards"], RESTOCK["recorded"]):
            key = policy.choose_key(parse_snapshot(_with_healing(raw, extra), policy._monrace_knowledge))
            fight = policy._quest_navigators[25].phase_battle
            answers[recorded["sequence"]] = (battle.PHASE_NAMES[fight.phase], key, policy.last_reason)
            policy.confirm_key_posted(recorded["key"])
        return answers

    def test_entered_with_four_the_floor_is_reached_and_recall_is_read(self):
        phase, key, reason = self.drive(0, RESTOCK["entry"]["healing"])[71941]
        self.assertEqual((phase, reason), ("ipsissimus", RESTOCK_REASON))
        self.assertTrue(key.startswith("r"), key)

    def test_entered_with_the_budget_the_fight_goes_on(self):
        force = STRATEGIES[25].required_force
        entry = quest_entry_supply.budget_entry(force)
        extra = entry - RESTOCK["entry"]["healing"]
        answers = self.drive(extra, entry)
        phase, key, reason = answers[71941]
        self.assertEqual(phase, "ipsissimus")
        self.assertNotEqual(reason, RESTOCK_REASON)
        self.assertFalse(key.startswith("r"), (key, reason))
        self.assertTrue(all(answer[2] != RESTOCK_REASON for answer in answers.values()))
        self.assertGreater(entry - 2, quest_entry_supply.budget_floor(force))


class BudgetSchemaTest(unittest.TestCase):

    def test_q25_rows_all_ask_the_budget(self):
        force = STRATEGIES[25].required_force
        self.assertEqual(force[quest_entry_supply.BUDGET], {"floor": 2, "drinks": 3})
        self.assertNotIn(quest_force_rows.OVER_MATCH, force)
        self.assertTrue(all(int(row["heal_potions"]) >= quest_entry_supply.budget_entry(force)
                            for row in [force, *force[quest_force_rows.ALTERNATIVES]]))

    def test_an_over_match_below_the_budget_is_refused_at_load(self):
        from hengbot.quest_strategies import _profile
        raw = json.loads(json.dumps(dataclasses.asdict(STRATEGIES[25])))
        raw["required_force"][quest_force_rows.OVER_MATCH] = {
            "min_hp": 700, "min_expected_dps": 400, "heal_potions": 2}
        with self.assertRaises(ValueError):
            _profile(raw)


if __name__ == "__main__":
    unittest.main()
