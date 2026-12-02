"""n1-a life-546: a mining set that outlived its cause filled the pack and stopped the town.

n1-a life-546 (Rogue Lv50) stopped on 2026-12-02 20:39:40 (build bot-71c25f177, turn 11139180) on
town:blocked:survival:recall_departure_ready, 21 minutes after the resume.  At the resume (20:18,
the visit of the 10:47 stop) the no-safe-destination fundraising opened a mining set
(``_no_safe_destination_set``, fundraising mode ``prepare``, two diggers and five Treasure
Detection scrolls wanted); the equipment swap then met the depth abilities and the visit left by
the ordinary departure to 45F.  Nothing ended the set: only a run's return or the town end's own
cycle did.  Five dives later the mode was still ``prepare`` when the character came back from
Angband 84F: both diggers were retained (spare_gear ``mining_planned``), the Home take of the
open set's digger used the pack's last reserve slot (19 of 23), the pack weighed 1986 against
1750 with every item retained, the Word of Recall and Cure Critical Wounds buys were refused for
the pack, and the town end stopped.  Not a regression of 71c25f177 or 78adc8477: the 31 rows
replay identically on 06975e862 and 34ac38f768.

The fix (town_end_mining ``carry``): any open mining set ends on a dive floor (a dungeon floor
outside the Yeek Cave, where no run goes) or on the town board back from one -- the visit left by
the ordinary departure, so the set's cause no longer held.

Fixture ``n1a-546-recall-ready-1202`` (tests/extract_n1a_546_recall_ready_1202_fixture.py): the
visit's town-arrival checkpoint and all 31 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-recall-ready-1202"
STOP_STEP = 30
STOP = "town:blocked:survival:recall_departure_ready"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class RecallReady546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.arrival_mode = policy._fundraising_mode
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index == STOP_STEP:
                    cls.board = board
                    cls.diggers = [policy._retention_reservation_detail(board, item)
                                   for item in board.inventory if item.is_digging_tool]
                    cls.relief = policy._weight_relief_selection(board)
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, key, policy.last_reason, policy._fundraising_mode))
                post(policy, recorded["key"])

    def test_the_recording_is_the_stop(self):
        self.assertEqual(self.arrival_mode, "prepare")
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)
        self.assertEqual(len(self.board.inventory), 19)
        self.assertEqual(sum(item.is_digging_tool for item in self.board.inventory), 2)

    def test_the_moot_set_ends_on_the_arrival(self):
        # The town board back from 84F ends the set the ordinary departure left open.
        self.assertIsNone(self.rows[0][3])

    def test_the_diggers_are_no_longer_retained(self):
        self.assertEqual(self.diggers, [(0, None), (0, None)])
        self.assertEqual(self.relief.route, "deposit")
        self.assertTrue(any(item.is_digging_tool for item in self.relief.deposits))

    def test_the_stop_board_does_not_stop(self):
        _index, key, reason, _mode = self.rows[STOP_STEP]
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertTrue(key, reason)


if __name__ == "__main__":
    unittest.main()
