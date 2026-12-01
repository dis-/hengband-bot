"""n1-b life-426: the town end takes back the hands a stalled mining set held, and re-arms.

n1-b life-426 (Klackon Magic-Eater Lv5, HP 102/102, 1414 gold, 135.0 of 135.0 lb) stopped in town
on 2026-12-01 23:29:22 (build bot-b81affe60, turn 154738) under
town:blocked:survival:combat_weapon_ready.  It came back from a Yeek cave 1F mining run with
シャベル in both hands and ショート・ソード (1d7) in the pack.  The visit's fundraise stayed in
"prepare" (gold below its trigger) with its kit short (Treasure Detection 0 of 5: the visit had
put its 5 scrolls in the Home, row 18) and its walk-in plan exhausted
(fundraise:fallback-exhausted-plan).  A mining set in "prepare" lends the hands
(mining_loadout ``hands_lent``), so the town re-arm declined (``_town_restore_weapon_key``), the
departure minimum's combat_weapon_ready (departure_leaf_classes MUST_HAVE, its rescue the
re-arm) stayed unmet, the set being open the 1F cycle could not start, and the town end named the
survival halt with the sword in the pack.  The same halt is reached on the tree before tonight's
commits (3b1b8fdbc1^): the lending rule is 2026-11-22's.

Fixture ``n1b-426-weapon-ready-halt-1201``
(tests/extract_n1b_426_weapon_ready_halt_1201_fixture.py): the town-arrival checkpoint and the
visit's 55 journal steps, replayed through the public ``choose_key`` with the live CLI's rewrites
(replay_town_arrival.cli_driver).

DECLARED CONSTRUCTED: (1) the checkpoint lacks the run's return mark the live process held
(``_mining_hands_returned``; without it the replay re-arms at step 41), so it is set at the load:
the replay then follows the recording to step 49; (2) from step 50 the replay takes the 1F
walk-in where the live visit stepped off to its town end, so the stop's board (step 54) is asked
of the town end itself (town_terminal ``town_end_key``, the one place a survival halt is named).
The fix: the town end, about to stop on combat_weapon_ready while a mining set holds the hands,
takes them back for the visit (mining_loadout ``reclaim_at_town_end``) and the re-arm wields the
sword.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import mining_loadout, town_terminal
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-426-weapon-ready-halt-1201"
MATCHED_STEPS = 50
STOP_STEP = 54
STOP = "town:blocked:survival:combat_weapon_ready"
SWORD = "ショート・ソード"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class WeaponReadyHalt426Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            policy._mining_hands_returned = True
            for index, (recorded, supply) in enumerate(steps[:STOP_STEP]):
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                cls.rows.append((index, recorded, key, policy.last_reason))
                post(policy, recorded["key"])
            cls.board = steps[STOP_STEP][1]()
            cls.lent = mining_loadout.hands_lent(policy, cls.board)
            cls.mode = policy._fundraising_mode
            with contextlib.redirect_stdout(io.StringIO()):
                cls.key = town_terminal.town_end_key(policy, cls.board)
            cls.reason = policy.last_reason
            cls.blocked = policy._town_blocked_reason

    def test_the_visit_replays_as_recorded_to_its_town_end(self):
        for index, recorded, key, reason in self.rows[:MATCHED_STEPS]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)

    def test_the_hands_were_lent_with_the_sword_in_the_pack(self):
        board = self.board
        self.assertEqual([item.name.split(" ")[0] for item in board.equipment
                          if item.slot in ("main_hand", "sub_hand")], ["シャベル", "シャベル"])
        self.assertTrue(any(item.name.startswith(SWORD) for item in board.inventory))
        self.assertEqual(self.mode, "prepare")
        self.assertTrue(self.lent)

    def test_the_town_end_re_arms_instead_of_stopping(self):
        self.assertIsNone(self.blocked)
        self.assertEqual(self.reason, "town:restore-combat-weapon")
        self.assertTrue(self.key.startswith("w"), self.key)


if __name__ == "__main__":
    unittest.main()
