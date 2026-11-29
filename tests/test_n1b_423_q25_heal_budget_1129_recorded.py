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
import string
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import quest25_battle as battle, quest_entry_supply, quest_force_rows
from hengbot.cli import _consume_response_sequence
from hengbot.model import SV_POTION_HEALING, SV_POTION_STAR_HEALING, TVAL_POTION, parse_snapshot
from hengbot.quest_strategies import load_quest_strategies
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-q25-heal-budget-1129"
STRATEGIES = load_quest_strategies(Path(__file__).resolve().parents[1] / "strategy" / "quests")
RESTOCK = json.loads(lzma.decompress((FIXTURE / "restock.json.xz").read_bytes()))
REQUEST_ROW = 35
HOME_ROW = 2        # the Home page (row 1 '1' entered the Home)
WALK_ROW = 10       # from here the constructed boards decide the recorded walk to the quest building
JOURNAL = [json.loads(line) for line in lzma.decompress(
    (FIXTURE / "journal.jsonl.xz").read_bytes()).decode("utf-8").splitlines()]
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


def _home_knowledge() -> list[dict]:
    """The Home list row 1 was answered with (row 0's '~9' scan)."""
    lines = JOURNAL[1]["inputs"]
    lines = json.loads(lines) if isinstance(lines, str) else lines
    return [row for row in map(json.loads, lines) if row.get("type") == "knowledge"][:1]


def _home_star_healing() -> dict:
    return next(item for item in _home_knowledge()[0]["knowledge"]["items"]
                if item["tval"] == TVAL_POTION and item["sval"] == SV_POTION_STAR_HEALING)


def _with_pack_item(raw: dict, stored: dict) -> dict:
    """DECLARED CONSTRUCTED: ``raw`` with the Home stack ``stored`` in the pack after its Healing."""
    raw = copy.deepcopy(raw)
    pack = raw["inventory"]
    item = {name: copy.deepcopy(stored.get(name, pack[0].get(name))) for name in pack[0]}
    at = next(index for index, held in enumerate(pack)
              if held["tval"] == TVAL_POTION and held["sval"] == SV_POTION_HEALING) + 1
    pack.insert(at, item)
    for index, held in enumerate(pack):
        held["slot"] = string.ascii_lowercase[index]
    return raw


def _home_scan(policy, case, taken: int) -> None:
    """DECLARED CONSTRUCTED: the Home list answering a '~9' scan, ``taken`` *Healing* out of it."""
    rows = copy.deepcopy(_home_knowledge())
    items = rows[0]["knowledge"]["items"]
    for item in items:
        if item["tval"] == TVAL_POTION and item["sval"] == SV_POTION_STAR_HEALING:
            item["count"] -= taken
    items[:] = [item for item in items if item["count"] > 0]
    scratch = TemporaryDirectory()
    case.addCleanup(scratch.cleanup)
    _consume_response_sequence([json.dumps(row, ensure_ascii=False) + "\n" for row in rows], policy,
                               lambda _key: True, policy._monrace_knowledge, parse_snapshots=False,
                               knowledge_ledger_path=Path(scratch.name) / "knowledge.jsonl")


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

    def test_short_on_the_pack_the_home_star_healing_is_the_take(self):
        policy, rows = self.policy(STRATEGIES)
        force = STRATEGIES[25].required_force
        entry = quest_entry_supply.budget_entry(force)
        decided = []
        for recorded, supply in rows[:HOME_ROW + 1]:
            board = supply()
            decided.append((policy.choose_key(board), policy.last_reason))
            policy.confirm_key_posted(recorded["key"])
        self.assertEqual(decided[:HOME_ROW], [(row["key"], row["reason"]) for row, _supply in rows[:HOME_ROW]])
        readiness = policy._fixed_quest_readiness
        self.assertFalse(readiness["verdict"])
        self.assertEqual(readiness["strategy_force"]["heal_potions"], {"measured": 4, "required": entry})
        self.assertEqual(readiness["strategy_force"]["failed"], ["heal_potions"])
        carry = policy._carry_procurement_strategy(board)
        self.assertEqual((carry.quest_id, carry.required_force["heal_potions"]), (25, entry))
        # The Home page of row 2 shows the three *Healing*: counted with the pack's four Healing
        # toward one carry (``_carry_strategy_potion_kin``), the Home take binds them
        # (``_home_procurement_batch_member`` / ``_procurement_missing_amount``).
        star = next(item for item in board.store.items
                    if item.tval == TVAL_POTION and item.sval == SV_POTION_STAR_HEALING)
        self.assertEqual(star.count, 3)
        target, branch = policy._carry_strategy_potion_target(board, star, carry)
        self.assertEqual(branch, "carry-strategy:heal-potions")
        self.assertGreaterEqual(target, entry)
        self.assertGreaterEqual(policy._procurement_missing_amount(board, star), entry - 4)
        self.assertTrue(policy._home_procurement_batch_member(board, star, carry))
        # No shop errand: no Temple table holds a Healing potion (store_potion_stock), and the
        # Black Market's shelf, seen at turn 5342515 with none and no restock since, proves that
        # stop fruitless (``_shelf_evidence_skips_need``).
        self.assertFalse([need for need in policy._town_need_candidates(board)
                          if need.category == "quest-healing"])

    def test_with_the_home_star_healing_carried_the_quest_is_requested(self):
        # DECLARED CONSTRUCTED: from row 3 on, the recorded boards with the three *Healing* in the
        # pack (the Home take above), and a '~9' scan answered with the arrival's Home list less
        # them; the walk to the quest building is the recording's.
        policy, rows = self.policy(STRATEGIES)
        for recorded, supply in rows[:HOME_ROW + 1]:
            policy.choose_key(supply())
            policy.confirm_key_posted(recorded["key"])
        star = _home_star_healing()
        answers = {}
        for recorded, _supply in rows[HOME_ROW + 1:]:
            raw = _with_pack_item(json.loads(JOURNAL[recorded["row"]]["line"]), star)
            key = policy.choose_key(parse_snapshot(raw, policy._monrace_knowledge))
            if policy.last_reason == "home:request-knowledge-scan":
                policy.confirm_key_posted(key)
                _home_scan(policy, self, taken=star["count"])
                key = policy.choose_key(parse_snapshot(raw, policy._monrace_knowledge))
            answers[recorded["row"]] = (key, policy.last_reason)
            policy.confirm_key_posted(key)
        walk = [row for row, _supply in rows[WALK_ROW:]]
        self.assertEqual([answers[row["row"]] for row in walk], [(row["key"], row["reason"]) for row in walk])
        self.assertEqual(answers[REQUEST_ROW], ("9q\x1b", "fixedquest:request"))
        readiness = policy._fixed_quest_readiness
        self.assertTrue(readiness["verdict"])
        self.assertEqual(readiness["strategy_force"]["heal_potions"], {
            "measured": 7, "required": quest_entry_supply.budget_entry(STRATEGIES[25].required_force)})
        board = parse_snapshot(_with_pack_item(json.loads(JOURNAL[REQUEST_ROW]["line"]), star),
                               policy._monrace_knowledge)
        carried = next(item for item in board.inventory
                       if item.tval == TVAL_POTION and item.sval == SV_POTION_STAR_HEALING)
        # Kept: every stash, sale and destruction path asks this reservation.
        self.assertEqual(policy._retention_reservation(board, carried), carried.count)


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
