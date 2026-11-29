"""Every fixed quest's in-quest supply floor against its entry requirement (2026-11-27).

n1-c life-223 (tests/test_n1c_223_q25_restock_1127_recorded): Quest 25 was entered with the two
Healing potions its row asked and Word of Recall was read on phase 2's first board, none drunk --
the restock's floor (2) and the entry requirement (``required_force.heal_potions`` lowered by
``over_match``) answered the same question apart.  Since 2026-11-29 both read Quest 25's healing
budget (``required_force.healing_budget``, quest_entry_supply ``budget_floor`` / ``budget_entry``;
tests/test_n1b_423_q25_heal_budget_1129_recorded).

The rule: a character that enters with exactly the entry requirement, nothing spent, does not leave
on a supply floor.  Asked here of every strategy file (strategy/quests) and every row a character can
be accepted on (the force, its ``force_alternatives``, its ``over_match``):

 * ``abort_conditions.recall_below_teleports`` (once_quest_recall ``below_scroll_floor``: fewer
   Teleportation scrolls than this): at or under every row's required count (``required_scrolls``,
   raised by ``teleport_scrolls_without_absorbed``);
 * Q25's healing budget floor (quest_entry_supply ``spent_to_floor``): entering with any row's count,
   nothing drunk, no leave; drunk down to the floor, the leave.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from pathlib import Path
from types import SimpleNamespace

from hengbot import quest_entry_supply
from hengbot.quest_force_rows import ALTERNATIVES, OVER_MATCH, TELEPORT_SCROLLS_WITHOUT_ABSORBED
from hengbot.quest_strategies import load_quest_strategies

STRATEGIES = load_quest_strategies(Path(__file__).resolve().parents[1] / "strategy" / "quests")
FLOOR = (0, 48, 25)


def _rows(force: dict) -> list[dict]:
    """The force and every row merged over it (``force_alternatives``, ``over_match``)."""
    rows = [force, *({**force, **row} for row in force.get(ALTERNATIVES, ()))]
    rule = force.get(OVER_MATCH)
    if isinstance(rule, dict):
        rows += [{**row, "heal_potions": min(int(row.get("heal_potions", 0)), int(rule["heal_potions"]))}
                 for row in list(rows) if "heal_potions" in rule]
    return rows


def _entered(count: int):
    policy = SimpleNamespace(**{quest_entry_supply.STATE: (FLOOR, {quest_entry_supply.HEALING: count})})
    snapshot = SimpleNamespace(floor_key=FLOOR, in_town=False, quests={25: SimpleNamespace(fixed=True)})
    return policy, snapshot


class ScrollFloorTest(unittest.TestCase):

    def test_no_row_enters_below_its_recall_scroll_floor(self):
        checked = []
        for quest_id, profile in sorted(STRATEGIES.items()):
            floor = profile.abort_conditions.get("recall_below_teleports")
            if floor is None:
                continue
            force = profile.required_force
            for row in _rows(force):
                required = int(row.get("required_scrolls", {}).get("teleport", 0))
                for entry in {required, max(required, int(force.get(TELEPORT_SCROLLS_WITHOUT_ABSORBED, 0)))}:
                    checked.append(quest_id)
                    self.assertGreaterEqual(entry, int(floor), (quest_id, row.get("note"), entry, floor))
        self.assertEqual(sorted(set(checked)), [25, 33])


class HealingFloorTest(unittest.TestCase):

    FORCE = STRATEGIES[25].required_force

    def floor(self) -> int:
        return quest_entry_supply.budget_floor(self.FORCE)

    def test_q25_entering_with_any_rows_count_does_not_leave(self):
        counts = sorted({int(row.get("heal_potions", 0)) for row in _rows(self.FORCE)})
        self.assertEqual(counts, [quest_entry_supply.budget_entry(self.FORCE)])
        for count in counts:
            policy, snapshot = _entered(count)
            self.assertFalse(quest_entry_supply.spent_to_floor(
                policy, snapshot, quest_entry_supply.HEALING, count, self.floor()), count)
            drunk = min(count - 1, self.floor())
            self.assertTrue(quest_entry_supply.spent_to_floor(
                policy, snapshot, quest_entry_supply.HEALING, drunk, self.floor()), count)

    def test_above_the_floor_no_leave_whatever_was_drunk(self):
        policy, snapshot = _entered(quest_entry_supply.budget_entry(self.FORCE))
        self.assertFalse(quest_entry_supply.spent_to_floor(
            policy, snapshot, quest_entry_supply.HEALING, self.floor() + 1, self.floor()))

    def test_no_record_the_first_count_stands_for_the_entry(self):
        policy, snapshot = _entered(2)
        delattr(policy, quest_entry_supply.STATE)
        snapshot.inventory = ()
        policy._exact_potion_count = lambda _snapshot, _sval: 2
        self.assertEqual(quest_entry_supply.entered_with(policy, snapshot, quest_entry_supply.HEALING), 2)
        self.assertEqual(getattr(policy, quest_entry_supply.STATE), (FLOOR, {quest_entry_supply.HEALING: 2}))
        self.assertFalse(quest_entry_supply.spent_to_floor(
            policy, snapshot, quest_entry_supply.HEALING, 2, self.floor()))


if __name__ == "__main__":
    unittest.main()
