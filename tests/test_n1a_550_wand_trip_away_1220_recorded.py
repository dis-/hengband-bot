"""The wands' Tower trip ends once it is back, whichever owner took it there and back (2026-12-20).

n1-a life-550 (Amberite Chaos Warrior Lv49) stopped at 2026-12-20 20:14:19 on
town:blocked:stage-deadline:buy.  At the recall read its wand trip (wand_tower_recharge, owner
2026-11-10 「資金に余裕があるとき魔法棒を塔でチャージする」) took the inn to Morivant (rows 26-27).
There the Black Market's look and the fixed quest's prepare-return (its plain way back to the
Outpost) answered before the trip's own key, which alone marked the trip away (``_errand_key``),
so back home the trip read as not yet left and took the inn again (row 40): 500 gold a leg, six
rounds, until the stage's deadline.

Supervisor 2026-12-20 (n1a-550-town-alternation-1220): the trip is marked away on every town
board away from its origin (wand_tower_recharge ``observe``), so its own ``_errand_key`` ends it
once it is back and the stay's one trip is not started again.

Recorded (tests/extract_n1a_550_wand_trip_away_1220_fixture.py, ``n1a-550-wand-trip-away-1220``):
the visit's town-arrival checkpoint (20:13:02) and its first 42 journal rows, replayed as the soak
CLI ran (``cli_driver``) through the public ``choose_key``; each row posts the recorded key, so the
boards stay the live ones.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import wand_tower_recharge
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-wand-trip-away-1220"
TRAVEL = wand_tower_recharge.TRAVEL_REASON
FIRST_TRIP = (26, 27)
MORIVANT_ROWS = (28, 29, 30, 31)
SECOND_TRIP = 40
OUTPOST, MORIVANT = 0, 2


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class WandTripAway1220RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        driver = cli_driver(Path(scratch.name))
        cls.policy, _journal, steps = load(FIXTURE, Path(scratch.name), driver=driver)
        cls.rows = []
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = cls.policy.choose_key(board)
                driver(cls.policy, board, key)
            stay = getattr(cls.policy, "_wand_recharge_stay", None)
            cls.rows.append({"row": index, "recorded": recorded["reason"], "key": key,
                             "reason": cls.policy.last_reason,
                             "town": cls.policy._effective_town_id(board),
                             "away": None if stay is None else stay.away})
            post(cls.policy, recorded["key"])

    def test_record(self):
        rows = self.rows
        for index in FIRST_TRIP:
            self.assertEqual(rows[index]["recorded"], TRAVEL)
        self.assertEqual({rows[index]["town"] for index in MORIVANT_ROWS}, {MORIVANT})
        self.assertEqual(rows[30]["recorded"], "fixedquest:prepare-return")
        self.assertEqual(rows[SECOND_TRIP]["recorded"], TRAVEL)
        self.assertEqual(rows[SECOND_TRIP]["town"], OUTPOST)

    def test_the_visit_departs_instead_of_taking_the_inn_again(self):
        rows = self.rows
        # The first trip replays as live (the wands are short, the gold spare).
        for index in FIRST_TRIP:
            self.assertEqual(rows[index]["reason"], TRAVEL, rows[index])
        # Before: False until the trip's own key answered at Morivant (it never did).
        self.assertTrue(rows[MORIVANT_ROWS[0]]["away"], rows[MORIVANT_ROWS[0]])
        # Before: town:wand-recharge:travel again (row 40); now the read goes on to the departure.
        self.assertNotEqual(rows[SECOND_TRIP]["reason"], TRAVEL, rows[SECOND_TRIP])
        self.assertTrue(str(rows[SECOND_TRIP]["reason"]).startswith("town:repetition-depart"),
                        rows[SECOND_TRIP])
        self.assertNotIn(TRAVEL, [row["reason"] for row in rows[FIRST_TRIP[1] + 1:]])


if __name__ == "__main__":
    unittest.main()
