"""The full Home's sale plan chooses the next quest once per board, not once per Home piece.

n1-d life-022 (2026-12-25 00:54, build bot-bdc59286e, BOT-SLOW): 13 decisions of one town visit took
6.3-11.4 s each.  The relief's plan for the Black Market's Staff of *Destruction*
(bm_destruction_fund ``plan``) asks the sale gates of every Home piece, each on a probe board of its
own (the pack with that piece), and the retention of each probe chose the fixed quest from the
start, since every quest answer is remembered per snapshot object.

Fixture (tests/extract_n1d_022_home_fund_1225_fixture.py): the visit's town-arrival checkpoint and
its first 7 rows, replayed through the public ``choose_key`` with the
soak CLI's rewrites.  The arrival decision makes the same plan the 13 slow ones made.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-022-home-fund-1225"
ROWS = 7
PLAN_ROW = 0   # decision 13827


class HomeFundQuestOnce1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.boards = [], []
        build, probe = HengbotPolicy._build_fixed_quest_head, HengbotPolicy._home_full_sale_candidate
        built, probed = [], []

        def counted_build(policy, snapshot):
            built.append(snapshot)
            return build(policy, snapshot)

        def counted_probe(policy, snapshot, item):
            probed.append(item)
            return probe(policy, snapshot, item)

        with (TemporaryDirectory() as raw,
              mock.patch.object(HengbotPolicy, "_build_fixed_quest_head", counted_build),
              mock.patch.object(HengbotPolicy, "_home_full_sale_candidate", counted_probe)):
            driver = cli_driver(Path(raw))
            policy, _journal, steps = load(FIXTURE, Path(raw), driver=driver)
            for recorded, supply in steps:
                board = supply()
                built.clear()
                probed.clear()
                with contextlib.redirect_stdout(io.StringIO()):
                    chosen = policy.choose_key(board)
                    reason = policy.last_reason
                    key = driver(policy, board, chosen)
                cls.rows.append((recorded, chosen, reason, len(built), len(probed)))
                if key:
                    policy.confirm_key_posted(key)
                    chain = policy.peek_staged_prompt_chain()
                    if chain is not None and staged_prompt_chain_matches(chain, key):
                        policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})

    def test_the_keys_are_the_recorded_ones(self):
        self.assertEqual(len(self.rows), ROWS)
        for recorded, chosen, reason, _built, _probed in self.rows:
            with self.subTest(row=recorded["row"]):
                self.assertEqual((chosen, reason), (recorded["key"], recorded["reason"]))

    def test_the_plan_chooses_the_quest_a_few_times_for_many_probes(self):
        _recorded, _chosen, _reason, built, probed = self.rows[PLAN_ROW]
        self.assertGreater(probed, 50)
        # Before: 145.  What is left are the probes of devices, bows and lights, which a quest reads.
        self.assertLess(built, 60, probed)


if __name__ == "__main__":
    unittest.main()
