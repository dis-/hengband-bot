"""The over-extension streak does not climb a character whose depth gates are met (n1-a life-550).

Recorded (tests/extract_n1a_550_depth_ratchet_1226_fixture.py): the Amberite Chaos-Warrior Lv50
(HP 1132, permanent speed +32, every depth row met) went from Angband 95F to 54F on 2026-12-26.

- ``n1a-550-depth-ratchet-1226``: the town arrival of 19:18:41 with the cap lowered to 54F and
  Angband saved on 56F.  The visit ends in Word of Recall; the landing on 56F was climbed
  (``angband-cap-95:ascend``) and the recall read on 54F answered the reset question y.
- ``n1a-550-pack-full-dive-1226``: the town arrival of 14:00:07, the end of a dive the full pack
  ended (1 item kept, 15 emergencies); the recorded streak went from 2 to 3 on it.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_cap, over_extension, overextend_ceiling
from hengbot.model import DUNGEON_ANGBAND, parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
RATCHET = FIXTURES / "n1a-550-depth-ratchet-1226"
PACK_FULL = FIXTURES / "n1a-550-pack-full-dive-1226"
RECORDED_CEILING = 54
LANDING, RECALL_READ = 24496481, 24501708


def decide(policy, board):
    """One decision through ``choose_key`` and its post, as the soak CLI does."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        key = policy.choose_key(board)
    reason = policy.last_reason
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
    return key, reason


class DepthRatchet550RecordedTest(unittest.TestCase):
    def arrival(self, fixture):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        return load(fixture, Path(scratch.name))

    def raw_board(self, turn):
        for line in lzma.decompress((RATCHET / "boards.jsonl.xz").read_bytes()).splitlines():
            raw = json.loads(line)
            if raw["turn"] == turn:
                return raw
        self.fail(f"no recorded board of turn {turn}")

    def test_the_next_dive_keeps_the_depth(self):
        policy, _journal, steps = self.arrival(RATCHET)
        self.assertEqual(overextend_ceiling.ceiling(policy), RECORDED_CEILING)
        for _recorded, supply in steps:
            decide(policy, supply())
        self.assertIsNone(overextend_ceiling.ceiling(policy))
        landing = self.raw_board(LANDING)
        self.assertEqual(landing["floor"]["level"], 56)
        board = parse_snapshot(landing, policy._monrace_knowledge)
        decide(policy, board)
        # The landing is no climb floor, and the next floor is no longer past the cap.
        self.assertFalse(angband_cap.climbing(board, policy))
        self.assertFalse(angband_cap.capped(board, 57, policy))
        # 54F, 56F saved: the recall read there was answered y (the next board saved 54F); now n.
        read = self.raw_board(RECALL_READ)
        self.assertEqual((read["floor"]["level"],
                          read["progress"]["dungeon_recall_depths"][str(DUNGEON_ANGBAND)]), (54, 56))
        self.assertTrue(angband_cap.reset_recall_depth(read, deepest=RECORDED_CEILING))
        self.assertFalse(angband_cap.reset_recall_depth(
            read, deepest=angband_cap.cap(DUNGEON_ANGBAND, policy)))

    def test_a_full_pack_is_no_evidence_against_the_depth(self):
        policy, _journal, steps = self.arrival(PACK_FULL)
        self.assertEqual((policy._target_empty_dives, policy._last_return_trigger), (2, "pack-full"))
        decide(policy, steps[0][1]())
        self.assertEqual(policy._dive_kept_loot, 1)
        self.assertEqual(policy._target_empty_dives, 2)

    def test_a_dive_its_depth_ended_still_advances_the_streak(self):
        policy, _journal, steps = self.arrival(PACK_FULL)
        # DECLARED CONSTRUCTED: the same dive ended by the 50F+ leave's own Recall.
        policy._last_return_trigger = "stuck:deep-recall"
        self.assertNotIn(policy._last_return_trigger, over_extension.UNRELATED_RETURNS)
        decide(policy, steps[0][1]())
        self.assertEqual(policy._target_empty_dives, 3)

    def test_the_limit_does_not_lower_the_cap_with_the_gates_met(self):
        policy, _journal, steps = self.arrival(PACK_FULL)
        # DECLARED CONSTRUCTED: the streak one dive short of the limit, the dive ended by its depth.
        policy._target_empty_dives = overextend_ceiling.HELD_DIVE_LIMIT - 1
        policy._last_return_trigger = "stuck:deep-recall"
        board = steps[0][1]()
        decide(policy, board)
        self.assertIsNone(angband_cap.board_ceiling(policy, board))
        self.assertEqual(policy._target_empty_dives, 0)
        self.assertIsNone(overextend_ceiling.ceiling(policy))
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), angband_cap.ANGBAND_DEPTH_CAP)


if __name__ == "__main__":
    unittest.main()
