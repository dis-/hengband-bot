"""Yeek cave 2F on n1-b life-433 (2026-12-07 12:41-12:43): the up-stairs walk wandered a sealed room.

The chain (Klackon Magic-Eater Lv2, a new life, skill_srh 19): a fall left the town return (scavenge
fundraising, no recall, no teleport, no digger) in a 7x5 room [13-19, 25-29] whose one open door [16,30]
led to a one-cell corridor stub [16,31].  A tunnel ends at a door (cave-generator.cpp make_doors ->
place_random_door, possibly secret), so the stub's way on is a secret door beside it.  Every wall had its
SEARCH_LIMIT (8) rounds -- a secret door beside the stub stays hidden after them 0.81^8 = 18% of the time
(player-move.cpp search: skill_srh% a direction) -- every frontier was written off, and
``fundraise:seek-upstairs-wander`` re-picked the least-visited neighbour every step, circling the room until
loop-detected (bot-decisions: every board of 25199-27703).

Now: the rounds a wall and a spot get come from the skill (policy_constants.secret_search_limit: the chest
search's 3% miss, 17 rounds at 19, never fewer than SEARCH_LIMIT), so the same boards search the walls --
the stub first -- instead of wandering.

Recorded: tests/fixtures/n1b-433-sealed-room-search-1207 (tests/extract_n1b_433_sealed_room_search_1207_fixture.py):
the captured boards, the floor's exploration ledger and the return's modes.

DECLARED CONSTRUCTED: the policy is a fresh one with the ledger and the five return modes the capture's
policy state held (the process's other state is not needed by the return); its ~f skill list is answered
with two untrained skills at Lv2.  The boards are fed in order as recorded (the keys do not move the player); the
run before the fix reproduces the recorded reason on every board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path

from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import SEARCH_LIMIT, secret_search_limit
from tests.support.recorded import EDIT

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-433-sealed-room-search-1207"
CASE = json.loads(lzma.decompress((FIXTURE / "case.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
WANDER = "fundraise:seek-upstairs-wander"
SEARCHING = {"fundraise:search", "fundraise:seek-secret-wall"}
STUB = Position(16, 31)


def _decide(deciding, raw, monrace):
    snapshot = parse_snapshot(copy.deepcopy(raw), monrace)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return (raw["turn"], snapshot.player.position, key, deciding.last_reason, snapshot.player.search_skill)


def replay(monrace, scratch: Path):
    ledger = scratch / "exploration-ledger.json"
    ledger.write_text(json.dumps(CASE["ledger"]), encoding="utf-8")
    deciding = HengbotPolicy(monrace_knowledge=monrace)
    deciding._exploration_ledger.path = ledger
    for name, value in CASE["modes"].items():
        setattr(deciding, name, value)
    deciding.consume_skill_knowledge(
        {"player": {"level": 2}, "knowledge": {"skills": [{"id": 1, "exp": 0}, {"id": 3, "exp": 0}]}})
    return [_decide(deciding, raw, monrace) for raw in CASE["boards"]], deciding


class N1b433SealedRoomSearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._scratch = tempfile.TemporaryDirectory()
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.rows, cls.deciding = replay(cls.monrace, Path(cls._scratch.name))

    @classmethod
    def tearDownClass(cls):
        cls._scratch.cleanup()

    def test_recording_wandered_every_board(self):
        self.assertEqual({WANDER}, {row["reason"] for row in CASE["recorded"]})
        self.assertEqual(8, SEARCH_LIMIT)
        spots = {(y, x): count for y, x, count in CASE["ledger"]["search_counts"]}
        self.assertEqual(SEARCH_LIMIT, spots[(STUB.y, STUB.x)])   # the stub's rounds were spent

    def test_search_rounds_follow_the_skill(self):
        self.assertEqual({19}, {row[4] for row in self.rows})
        self.assertEqual(17, secret_search_limit(19))
        self.assertEqual(SEARCH_LIMIT, secret_search_limit(None))
        self.assertEqual(SEARCH_LIMIT, secret_search_limit(60))

    def test_no_board_wanders(self):
        self.assertEqual([], [row for row in self.rows if row[3] == WANDER])
        self.assertEqual(set(), {row[3] for row in self.rows} - SEARCHING)

    def test_stub_is_searched(self):
        stub = [row for row in self.rows if row[1] == STUB]
        self.assertTrue(stub)
        self.assertTrue(all(row[2] == "s" and row[3] == "fundraise:search" for row in stub), stub)

    def test_spent_search_takes_the_no_progress_escape(self):
        # DECLARED CONSTRUCTED: the replayed policy with every spot's and wall's rounds spent (the 3%
        # case: the search found nothing).  No Recall, no Teleportation, no stair is known: the
        # escape's visible stop answers at once, not a wander circling to the loop guard.
        deciding = self.deciding
        limit = secret_search_limit(19)
        for counts in (deciding._search_counts, deciding._wall_search_counts):
            for y in range(10, 23):
                for x in range(22, 35):
                    counts[(y, x)] = limit
        row = _decide(deciding, CASE["boards"][-1], self.monrace)
        self.assertEqual("livelock:exhausted", row[3])


if __name__ == "__main__":
    unittest.main()
