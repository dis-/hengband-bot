"""n1-a life-546: the Home cap tidy waits for the visit's equipment work.

n1-a life-546 (Rogue Lv50, 22477 gold, the Home at 239 of 240) stopped in town on 2026-12-01
23:48:00 (build bot-ce70b04e7, turn 10815573) under
town:blocked:depth-gate:destination-79:missing-destruction,resist_pois.  It came back from a
breakout dig with the 穴掘りのドワーフのつるはし in the main hand and the 殺戮の青龍刀 and the
反射のドラゴン・シールド {r毒} in the pack.  The visit's equipment target (band 49) wore the
(聖戦者)カオス・ブレード and the 尊厳の宝冠 {r毒} from the Home: one plan over several sessions.  On
the arrival board, before the equipment target was read, the Home cap tidy began (home_cap
``begin``; 2026-12-01 b932219c66 let it begin with the pack at its reserve and shed sensed-average
gear) and filed the take of a 薙刀 {並} (step 1), taken out on step 2.  The swap then deposited the shield (step 6)
and the pick (step 9); between its sessions the tidy took and destroyed another ware (steps
15-16), the Home's addresses moved, the swap's withdrawals ended as
home:atomic-withdraw-target-unobserved (step 17) and home:route-claim-unfulfilled (step 19), and
the visit left with no shield and no crown: resist_pois missing, the depth gate refused every
destination, and the fundraising fallback stopped.

Fixture ``n1a-546-destination-79-1201`` (tests/extract_n1a_546_destination_79_1201_fixture.py):
the town-arrival checkpoint and the visit's 32 journal steps, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver).  The fix: the tidy
waits while the visit's equipment work is open (home_cap ``equipment_work_open``: the policy's
``_outstanding_equipment_work``) and a tidy begun before the target was read yields before its
first take (``yield_to_equipment``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import home_cap
from hengbot.home_full_relief import relief_of
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-destination-79-1201"
TAKE_STEP, SHIELD_STEP, STOP_STEP = 2, 6, 31
STOP = "town:blocked:depth-gate:destination-79:missing-destruction,resist_pois"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class Destination79Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps[:TAKE_STEP + 1]):
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                relief = relief_of(policy)
                cls.rows.append((index, recorded, board, key, policy.last_reason,
                                 home_cap.equipment_work_open(policy),
                                 None if relief is None else (relief.cap, relief.withdrawn)))
                post(policy, recorded["key"])

    def test_the_recorded_visit(self):
        self.assertEqual(self.recorded[1]["reason"], "home:cap-tidy-withdraw")
        self.assertEqual(self.recorded[TAKE_STEP]["reason"], "home-errand:atomic-withdraw:full-home-sale")
        self.assertEqual(self.recorded[SHIELD_STEP]["key"], "dr")
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)

    def test_the_arrival_returns_the_weapon_before_any_tidy(self):
        # 2026-12-02 (equip-atomic-1201, home_cap ``equipment_work_open`` with the board): the
        # tidy does not begin while the digger holds the hand the target's weapon returns to;
        # the arrival re-arms first (the recording walked to the Home and began the tidy).
        _index, recorded, _board, key, reason, _open, relief = self.rows[0]
        self.assertEqual((recorded["key"], recorded["reason"]), ("4", "shop:approach"))
        self.assertEqual((key, reason), ("wsn", "breakout:restore-combat-weapon"))
        self.assertIsNone(relief)
        for index, _recorded, _board, _key, reason, _open, relief in self.rows[:TAKE_STEP]:
            with self.subTest(step=index):
                self.assertFalse(reason.startswith("home:cap-tidy"), reason)
        board = self.rows[0][2]
        self.assertEqual({item.slot: item.name.split(" ")[0] for item in board.equipment}["main_hand"],
                         "穴掘りのドワーフのつるはし")
        self.assertTrue(any(item.name.startswith("反射のドラゴン・シールド") for item in board.inventory))

    def test_the_tidy_takes_nothing_while_the_equipment_work_is_open(self):
        _index, _recorded, _board, key, reason, open_work, relief = self.rows[TAKE_STEP]
        self.assertTrue(open_work)
        self.assertNotIn("full-home-sale", reason)
        self.assertFalse(key.startswith("5") and "p" in key and "full-home" in reason, key)
        self.assertIsNone(relief)


if __name__ == "__main__":
    unittest.main()
