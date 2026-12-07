"""Quest 34 on n1-b life-434 (2026-12-07 14:32-14:33): the Magic-Eater meleed the killer bee to its death.

The chain (Mindflayer Magic-Eater CL6, 92 HP, STR 12; every new life takes Q34, owner 2026-11-28): the
quest was accepted on the absorbed Magic Missile (QUEST_34 ``absorbed_attack``: 17 uses, owner 2026-11-29
「魔道具術師は開始直後にマジックミサイルを取り込むだけでQ34をクリアできる」), and the stands spent them on
the cloaker and the two death swords: the last 'mBp2' at turn 1620 was answered empty and a torch was
thrown on the same turn.  The plan then went for the bee with none back and HP 62/92 (1636 on), opened its
room and, beside it, its melee rung swung (``quest-strategy:melee``; under the plan's 30% line the combat
rung's ``melee``): 1.76 expected damage an action at the bee's AC 34, 0.10 once its LOSE_STR stings took
STR 12 to 3.  Neither weighed the missile beside the bee (me_ranged_first ``applies``: quest floors keep
their plans), the emergency ladder above them had nothing to use (no potion, no scroll; the bee at +10
outruns any walk: threat_tiers ``cannot_escape``), and the bee killed it at turn 2037 (HP 72 -> 4 in 9
boards).

Now: before the final target the Magic-Eater short of the row's uses rests them back
(quest_absorbed_attack ``final_target_recharge_key``; with the bee in view behind the shut glass, a
step back to the last stand first), and on a floor whose plan counts the absorbed attack against the
monster beside the player every rung weighs the missile with the blows (me_ranged_first ``plan_counts``).

Recorded: tests/fixtures/n1b-434-q34-bee-melee-1207.json.xz (tests/extract_n1b_434_q34_bee_melee_1207_fixture.py):
the birth board and every Q34 board (442-2037) of the life, decided in order through ``choose_key`` by a
fresh production policy primed on the birth board; the run before the fix reproduces every recorded
Q34 reason and key.

DECLARED CONSTRUCTED: the absorbed lists (the snapshot log does not carry them): the Magic Missile row
of 17 (the death dump: 「マジック・ミサイル (17)」), 17 uses at the entry and 0 from 1620 (the recorded
empty answer), and the uses the rests are read back at (2, 4) on the boards named in each test.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import pickle
import tempfile
import unittest
from pathlib import Path

from hengbot import quest_absorbed_attack
from hengbot.magic_eater import MISSILE_REASON
from hengbot.me_device_attacks import observe_lists
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy
from tests.test_me_device_attacks import power_list, row

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-434-q34-bee-melee-1207.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
BOARDS = {raw["turn"]: raw for raw in CASE["boards"]}
MISSILE = "マジック・ミサイル"
ENTRY, EMPTY, FINAL_PHASE, IN_SIGHT, BESIDE, UNDER_LINE = 442, 1620, 1636, 1777, 1976, 2017


class N1b434Q34BeeMeleeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls._scratch = tempfile.TemporaryDirectory()
        policy = _policy(Path(cls._scratch.name), cls.monrace)
        birth = CASE["birth"]
        policy.prime(parse_snapshot(copy.deepcopy(birth), cls.monrace))
        cls.decided = cls._run(policy, cls.monrace, {ENTRY: 17, EMPTY: 0}, ENTRY, FINAL_PHASE)
        cls.at_final_phase = pickle.dumps(policy)

    @classmethod
    def tearDownClass(cls):
        cls._scratch.cleanup()

    @staticmethod
    def _list(policy, monrace, turn, uses):
        listed = dict(copy.deepcopy(BOARDS[turn]), _magic_eater_power_list=power_list(
            "wand", row(MISSILE, 5, current=uses, count=17)))
        observe_lists(policy, parse_snapshot(listed, monrace))

    @staticmethod
    def _decide(policy, monrace, raw):
        policy._skill_exp_cache = (0, 0, raw["player"]["level"], policy._town_visit_epoch)
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = str(policy.choose_key(board))
        policy.confirm_key_posted(key)
        return key, policy.last_reason

    @classmethod
    def _run(cls, policy, monrace, lists, first, stop):
        """Decide the recorded boards ``first`` <= turn < ``stop`` in order, the lists shown first."""
        decided = []
        for turn in sorted(BOARDS):
            if turn < first or turn >= stop:
                continue
            if turn in lists:
                cls._list(policy, monrace, turn, lists[turn])
            decided.append((turn, *cls._decide(policy, monrace, BOARDS[turn])))
        return decided

    def _from_final_phase(self, uses):
        policy = pickle.loads(self.at_final_phase)
        self._list(policy, self.monrace, FINAL_PHASE, uses)
        return policy

    def test_recording_meleed_the_bee_to_death(self):
        recorded = {row["turn"]: row for row in CASE["recorded"]}
        self.assertEqual("quest-strategy:approach-final-door", recorded[FINAL_PHASE]["reason"])
        for turn in (BESIDE, 1990, 1997):
            self.assertEqual(("quest-strategy:melee", "6"), (recorded[turn]["reason"], recorded[turn]["key"]))
        for turn in (UNDER_LINE, 2026, 2037):
            self.assertEqual(("melee", "6"), (recorded[turn]["reason"], recorded[turn]["key"]))
        self.assertEqual(4, BOARDS[2037]["player"]["hp"])

    def test_replay_reproduces_the_stands(self):
        # Turn 1620 has two decisions: 'mBp2', and the torch after the game answered it empty (the
        # executor's reading, not on the board).
        recorded = {}
        for row in CASE["recorded"]:
            recorded.setdefault(row["turn"], set()).add((row["reason"], row["key"]))
        for turn, key, reason in self.decided:
            self.assertIn((reason, key), recorded[turn], turn)

    def test_empty_missile_rests_before_the_final_door(self):
        policy = self._from_final_phase(0)
        key, reason = self._decide(policy, self.monrace, BOARDS[FINAL_PHASE])
        self.assertEqual((quest_absorbed_attack.RECHARGE_REASON, "R100\r"), (reason, key))

    def test_rest_goes_on_until_the_row_uses(self):
        policy = self._from_final_phase(0)
        self._decide(policy, self.monrace, BOARDS[FINAL_PHASE])
        raw = copy.deepcopy(BOARDS[FINAL_PHASE])
        raw["turn"] += 1000
        self._list(policy, self.monrace, FINAL_PHASE, 2)
        self.assertEqual(quest_absorbed_attack.RECHARGE_REASON, self._decide(policy, self.monrace, raw)[1])
        raw["turn"] += 1000
        self._list(policy, self.monrace, FINAL_PHASE, 4)
        self.assertEqual("quest-strategy:approach-final-door", self._decide(policy, self.monrace, raw)[1])

    def test_short_in_sight_of_the_shut_room_steps_back_to_the_stand(self):
        policy = self._from_final_phase(4)
        self._run(policy, self.monrace, {}, FINAL_PHASE, IN_SIGHT)
        self._list(policy, self.monrace, IN_SIGHT, 1)
        key, reason = self._decide(policy, self.monrace, BOARDS[IN_SIGHT])
        self.assertEqual(quest_absorbed_attack.RECHARGE_WALK_REASON, reason)
        self.assertIn(key, {"1", "2", "4"})

    def test_beside_the_bee_the_missile_is_weighed(self):
        policy = self._from_final_phase(4)
        self._run(policy, self.monrace, {}, FINAL_PHASE, BESIDE)
        self._list(policy, self.monrace, BESIDE, 4)
        self.assertEqual((MISSILE_REASON, "mBp6"), self._decide(policy, self.monrace, BOARDS[BESIDE])[::-1])

    def test_under_the_plan_line_the_combat_rung_weighs_it_too(self):
        policy = self._from_final_phase(4)
        self._run(policy, self.monrace, {}, FINAL_PHASE, UNDER_LINE)
        self._list(policy, self.monrace, UNDER_LINE, 2)
        self.assertEqual((MISSILE_REASON, "mBp6"), self._decide(policy, self.monrace, BOARDS[UNDER_LINE])[::-1])


if __name__ == "__main__":
    unittest.main()
