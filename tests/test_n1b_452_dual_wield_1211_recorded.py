"""A second weapon whose hand never hits is taken off (n1-b life-452, 2026-12-11).

Owner 2026-12-11 (verbatim): 「n1-b ものすごく弱い二刀流をしているが装備は正しいか？」.  n1-b life-452
(Mindflayer Magic-Eater CL8-9, fighting skill 42, two-weapon skill 0) wore Broad Spear (1d9) (+5,+5)
{Q34} with Cutlass (1d7) (+2,+1) in the sub hand from 02:09:43: the board's hands read to-hit -97
and -91 (the two-weapon penalty, player-status.cpp:1824 calc_double_weapon_penalty, 107 for the
10.0 lb polearm and 98 for the 11.0 lb cutlass at skill 0), so almost every blow missed.

The penalty was computed right.  The loadout search read every hit chance at AC 100: at a fighting
skill of 42 the spear alone already sits at the 5% floor of hit_chance (attack-accuracy.cpp:44-53,
reliability 63 < 75), so the penalty cost nothing and the second hand added 5% of its damage: the
spear alone 0.50, with the cutlass 0.75.  The search now reads the hit chance at the armour of the
encounters it values the loadout against (equipment_encounters.armour_mix; the supervisor
2026-12-11, replacing the owner's 2026-10-31 / 11-01 「AC100 で比べる」): the spear alone hits about
78% of the 19F band's monsters, about 9 a turn, and the two-weapon set stays at 5% in each hand.

Recorded (tests/extract_n1b_452_dual_wield_1211_fixture.py): the town-arrival checkpoint of 02:15:12
(the next visit; the server no longer keeps the 02:09 one) and its 29 journal rows, in which the
character still wears both weapons and descends without a swap.  From row 0 the bot's keys differ
from the record's (it takes the cutlass off); the boards stay the recorded ones, so the later rows
only check that no decision blocks or raises.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-452-dual-wield-1211"
SPEAR = "ブロード・スピア (1d9) (+5,+5)"
CUTLASS = "カットラス (1d7) (+2,+1)"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def hand_names(loadout):
    return {slot: owned.item.name for slot, owned in loadout.slots
            if slot in ("main_hand", "sub_hand")}


class DualWield452RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.policy = policy
        cls.rows = []
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
                if index == 0:
                    cls.preparation = policy._prepare_equipment_optimization(board)
                    session = policy._equipment_transaction_session
                    cls.actions = () if session is None else session.plan.actions
            cls.rows.append((recorded, (key, policy.last_reason), board))
            post(policy, key)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_recorded_board_wears_both_weapons(self):
        _recorded, _decided, board = self.rows[0]
        worn = {item.slot: item.name for item in board.equipment}
        self.assertTrue(worn["main_hand"].startswith(SPEAR), worn)
        self.assertTrue(worn["sub_hand"].startswith(CUTLASS), worn)
        self.assertLess(board.player.sub_hand_to_h, -80)

    def test_the_spear_alone_is_the_target(self):
        result = self.preparation.result
        self.assertEqual(self.preparation.blockers, ())
        best = result.best.loadout
        self.assertNotEqual(best.hand_mode, "dual_wield")
        hands = hand_names(best)
        self.assertTrue(hands["main_hand"].startswith(SPEAR), hands)
        self.assertNotIn("sub_hand", hands)
        evaluator = self.policy._warrior_evaluator_cache.evaluator
        alone = evaluator(best).melee
        both = evaluator(self.preparation.current).melee
        # Read at the encounters' armour: the spear alone lands most blows, the pair barely any.
        self.assertGreater(alone.hands[0].hit_chance, 0.5)
        self.assertEqual([hand.hit_chance for hand in both.hands], [0.05, 0.05])
        self.assertGreater(alone.expected_dps, 5 * both.expected_dps)

    def test_the_transaction_takes_the_cutlass_off(self):
        recorded, decided, _board = self.rows[0]
        self.assertEqual(recorded["reason"], "shop:travel")
        self.assertEqual(decided, ("tb", "equipment-transaction:takeoff"))
        self.assertTrue(self.actions)
        first = self.actions[0]
        catalogue = {owned.id: owned.item.name for owned in self.policy._equipment_catalog.items}
        self.assertEqual((first.kind, first.target_slot), ("takeoff", "sub_hand"))
        self.assertTrue(catalogue[first.item_id].startswith(CUTLASS), catalogue[first.item_id])
        self.assertFalse(any(action.kind in ("equip", "wield", "reposition")
                             and action.target_slot == "sub_hand" for action in self.actions))

    def test_nothing_blocks(self):
        for recorded, decided, _board in self.rows:
            self.assertFalse(str(decided[1]).startswith("town:blocked"), recorded)


if __name__ == "__main__":
    unittest.main()
