"""n1-e life-012 (2026-12-14 21:08:51, town:blocked:survival:food_ready, build bot-9099745c2).

After the restart at 21:08:26 the drained-staple relief (n1e-mana-no-charges-1214) bought the
透明物体感知の杖 (10回分) for 339 gold (decision 10) and ate one charge (decision 11, 「あと 9 回分の
魔力が残っている」).  The staff sequence opened its Tower fundraising run (decision 12,
me-staff:fundraise:travel-recharge:7440), the run went to the Yeek Cave 1F (decision 72), and at
decision 95 ``magic_eater.absorb_key`` absorbed that staff on the floor (「透明物体感知の杖 (9回分)の
魔力を取り込んだ。」).  With nothing edible left the run left the floor (decisions 97-107, gold 1045
unchanged), the sequence opened another run (decision 108), the mining departure refused it for the
food (``_fundraising_food_ready``) and the town end closed the set and stopped on food_ready
(decision 109).

Constructed from the capture (bot-decisions.jsonl.gz rows 95-96 and state.jsonl.gz): the player
(class 16, Zombie race 25, MANA food, Lv37, HP 750 full, gold 1045, food normal) on the Yeek Cave 1F
(dungeon 2, level 1), the pack's staple (tval 65 sval 24, count 10, 0 charges) and the staff
(tval 55 sval 14, 9 charges, known), and the staff sequence's absorption record from the earlier
capture's policy-state.json.gz.  The other pack items (potions, scrolls, bolts) are left out.
"""
import tests  # noqa: F401 -- runtime-file isolation

from dataclasses import replace
import unittest

from hengbot import magic_eater, me_device_policy, me_staff_sequence
from hengbot.model import Position, Snapshot, TVAL_STAFF, TVAL_WAND
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import FOOD_TYPE_MANA, MANA_FOOD_CHARGE_TARGET
from policy_fixtures import grid, item, player

ZOMBIE = 25
MAGIC_EATER = 16
SV_WAND_WONDER = 24
SV_STAFF_DETECT_INVISIBLE = 14
YEEK_CAVE = 2
ABSORBED = {"staff:10": 69, "staff:12": 16, "staff:13": 39, "staff:15": 55, "staff:22": 8,
            "staff:5": 99, "staff:8": 70, "staff:9": 17, "wand:23": 9, "wand:6": 12}


def staple(charges=0):
    return item("f", TVAL_WAND, SV_WAND_WONDER, count=10, charges=charges, pval=charges,
                name=f"謎の魔法棒 ({charges}回分)")


def staff(charges=9):
    return item("g", TVAL_STAFF, SV_STAFF_DETECT_INVISIBLE, charges=charges, pval=charges,
                name=f"透明物体感知の杖 ({charges}回分)")


def board(*, staple_charges=0, staff_charges=9):
    you = replace(player(20, 20, hp=750, max_hp=750, level=37, food=5000,
                         food_type=FOOD_TYPE_MANA, gold=1045, class_id=MAGIC_EATER),
                  race_id=ZOMBIE)
    return Snapshot(you, {Position(20, 20): grid(20, 20)}, [],
                    inventory=[staple(staple_charges), staff(staff_charges)],
                    floor_key=(YEEK_CAVE, 1, 0))


def policy_with_record():
    policy = HengbotPolicy()
    me_staff_sequence.state(policy).absorbed = dict(ABSORBED)
    return policy


class DrainedStapleFoodNotAbsorbedTest(unittest.TestCase):
    def test_drained_staple_keeps_its_only_food_from_absorption(self):
        policy = policy_with_record()
        snapshot = board()
        self.assertIsNone(me_device_policy.absorb_candidate(policy, snapshot))
        self.assertIsNone(magic_eater.absorb_key(policy, snapshot, []))
        # The kept staff stays what the hunger eats.
        hungry = replace(snapshot, player=replace(snapshot.player, food_state="hungry"))
        self.assertEqual(policy._find_edible(hungry).slot, "g")

    def test_staple_that_meets_the_food_target_lets_the_staff_be_absorbed(self):
        policy = policy_with_record()
        snapshot = board(staple_charges=MANA_FOOD_CHARGE_TARGET)
        self.assertEqual(me_device_policy.absorb_candidate(policy, snapshot).slot, "g")
        self.assertEqual(magic_eater.absorb_key(policy, snapshot, []), "Gg")

    def test_staple_short_by_one_still_keeps_the_first_food_device(self):
        # drained_staple_food keeps carried devices up to the charges the staple lacks; a staple
        # at 14 lacks 1, and the first carried food device covers it, so that device is kept.
        policy = policy_with_record()
        snapshot = board(staple_charges=MANA_FOOD_CHARGE_TARGET - 1)
        self.assertIsNone(me_device_policy.absorb_candidate(policy, snapshot))


if __name__ == "__main__":
    unittest.main()
