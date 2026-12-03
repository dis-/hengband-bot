"""Q33's reward is worth taking when the gear search would wear it (n1-c life-228, 2026-12-03 13:02).

Owner 2026-12-03 (verbatim): 「Q33の現在の取り扱いについて。現在3キャラとも長時間プレイしているが足装備が
貧弱。少なくとも現在のbotにとってはQ33の報酬は非常に有用であることがわかる。」  n1-c life-228 (Zombie
Magic-Eater Lv50, permanent +25 from two Rings of Speed (+10, +11), home from Angband 90F+) met the 91F
+25 gate, so quest_value read Q33 (reward ★シヴァの化身の軟革ブーツ, artifact 63: speed +4, DEX +4,
free action, levitation, resist nexus) as "no-need" while it wore ドラゴン・ブーツ [5,+17] {r毒}.

Recorded: the town-arrival checkpoint of the 13:02:46 visit and journal rows 0-7
(tests/extract_n1c_228_q33_reward_1203_fixture.py), through the public choose_key.  Row 0 runs the
visit's gear search (its target fixed); from the next decision the search with the reward added
wears the boots, and Q33 is "upgrade", taken (min_cl 46) and the fixed-quest head.

DECLARED CONSTRUCTED: ``MemoHitVisitTest`` starts a new visit epoch on the same inputs (the 13:06
visit of the same life held the 12:59 visit's target: its search only hit the memo, which fixed no
target and left the shelf evaluation answering False); ``ReadinessTest`` adds ten Potions of
Healing to the board (the only failed row of Q33's force) to show the request walk that follows.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import dataclasses
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from support.town_arrival_fixture import load
from hengbot import ability_sources, equipment_target, quest_reward_item, quest_supply_gate, quest_value, resist_alternatives
from hengbot.model import TVAL_POTION
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-q33-reward-1203"
QUEST = 33
SHIVA = 63
SV_POTION_CURE_CRITICAL = 36
SV_POTION_HEALING = 37
TAKE = {"quest": QUEST, "take": True, "why": "upgrade", "needs": [], "binding": False, "min_cl": 46}


class _Visit(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.policy, self.recorded, self.steps = load(FIXTURE, Path(scratch.name))

    def decide(self, row: int, board=None):
        board = self.steps[row][1]() if board is None else board
        key = self.policy.choose_key(board)
        return board, key, self.policy.last_reason

    def q33(self) -> dict | None:
        return quest_value.facts(self.policy).get(str(QUEST))


class RewardPathTest(_Visit):

    def test_the_recorded_board(self):
        board = self.steps[0][1]()
        player = board.player
        self.assertEqual((player.level, player.speed), (50, 145))   # +25 permanent, hasted +10
        feet = next(item for item in board.equipment if item.slot == "feet")
        self.assertIn("[5,+17]", feet.name)
        self.assertEqual(board.quests[32].status, 4)   # Q32 rewarded; Q33 untaken (not on the board)
        self.assertNotIn(QUEST, board.quests)

    def test_the_gear_search_wears_the_boots_and_q33_is_taken(self):
        for row in range(3):
            self.decide(row)
        self.assertEqual(self.q33(), TAKE)
        board, _key, _reason = self.decide(3)
        self.assertEqual(self.q33(), TAKE)
        self.assertEqual(self.policy._fixed_quest_head(board).id, QUEST)
        row = quest_reward_item.reward_row(SHIVA)
        self.assertTrue(self.policy._shelf_candidate_worn(board, row))
        # The speed gate path is not what took it: +25 meets 91F's gate.
        self.assertEqual(quest_value.verdict(self.policy, board, QUEST).needs, frozenset())

    def test_without_the_reward_path_q33_is_passed_over(self):
        with mock.patch.object(quest_value, "_reward_worn", return_value=False):
            for row in range(4):
                board, _key, _reason = self.decide(row)
            head = self.policy._fixed_quest_head(board)
        self.assertEqual(self.q33()["why"], "no-need")
        self.assertTrue(head is None or head.id != QUEST)

    def test_q33s_supplies_are_admitted_as_its_readiness_reads_the_resistances(self):
        """The supply gate asked the force's resistances a second way (no telepathy for blindness)
        and refused Q33's Healing potions while the readiness failed on them alone."""
        for row in range(4):
            board, _key, _reason = self.decide(row)
        profile = self.policy.approved_quest_strategy(QUEST)
        self.assertNotIn("resist_blind", ability_sources.held_abilities(board.player))
        self.assertTrue(resist_alternatives.blind_covered_by_telepathy(board))
        self.assertTrue(quest_supply_gate.other_conditions_met(self.policy, board, profile))
        carry = self.policy._carry_procurement_strategy(board)
        self.assertEqual((carry.quest_id, carry.required_force["heal_potions"]), (QUEST, 10))
        readiness = self.policy._fixed_quest_readiness
        self.assertFalse(self.policy._fixed_quest_ready(board, QUEST))
        self.assertEqual(readiness["strategy_force"]["failed"], ["heal_potions"])


class MemoHitVisitTest(_Visit):
    """A visit whose gear inputs are the stored search's fixes that search as its target."""

    def _next_visit(self):
        self.decide(0)
        self.policy._town_visit_epoch += 1
        for row in range(1, 4):
            self.decide(row)

    def test_a_memo_hit_visit_reads_the_reward(self):
        self._next_visit()
        self.assertIsNotNone(equipment_target.visit_target(self.policy, self.policy._town_visit_epoch))
        self.assertEqual(self.q33(), TAKE)

    def test_without_the_memo_target_the_visit_never_reads_it(self):
        with mock.patch.object(HengbotPolicy, "_fix_memo_visit_target", lambda *args: None):
            self._next_visit()
        self.assertIsNone(equipment_target.visit_target(self.policy, self.policy._town_visit_epoch))
        self.assertEqual(self.q33()["why"], "no-need")


class ReadinessTest(_Visit):

    def test_with_the_healing_potions_the_town_walks_to_take_q33(self):
        board = self.steps[0][1]()
        cure = next(item for item in board.inventory
                    if item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL)
        used = {item.slot for item in board.inventory}
        healing = dataclasses.replace(cure, sval=SV_POTION_HEALING, name="10服の 体力回復の薬", count=10,
                                      slot=next(letter for letter in "abcdefghijklmnopqrstuvw"
                                                if letter not in used))
        board = dataclasses.replace(board, inventory=tuple(sorted((*board.inventory, healing),
                                                                  key=lambda item: item.slot)))
        reasons = [self.decide(0, board)[2] for _ in range(3)]
        self.assertEqual(reasons[-1], "fixedquest:request:approach", reasons)
        self.assertTrue(self.policy._fixed_quest_ready(board, QUEST))


if __name__ == "__main__":
    unittest.main()
