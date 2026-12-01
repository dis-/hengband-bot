"""Quest 34 on n1-b life-425 (2026-12-01 22:13:39-22:14:34): the final source's wait repeated on [5,14].

The chain (Klackon Magic-Eater Lv6, HP 112/112, a new life; every new life takes Q34, owner 2026-11-28):
the cloaker and both death swords were killed from their throwing points, the final door and its sequence
opened, and the killer bee (race 174, mobile) fought twice in its room and fled out of view.  The quest
stayed open (status 1, KILL_ALL).  Then, three runs in a row (one restart after each loop-detected):

 * the placement sweep walked the battlefield; at [9,7] the bee showed for one board, awake;
 * that board's hold verdict (quest_sweep_target.hold_kept, n1-a life-538 Q32 2026-11-26) was kept for
   UNSEEN_GAME_TURNS (1000) after the bee was last shown, so ``may_leave_hold`` stayed False and the
   placement sweep was gated off.  Q34 has no hold position: nothing took the player anywhere;
 * the final-target phase walked to the bee's placement [3,13] (approach-final-target), saw it empty from
   [5,14] and answered ``quest-strategy:final-source-cleared`` '5' -- on every board, an unregistered wait
   -- until loop-detected (29 decisions, ~460 game turns), at 216663, 217510 and 218419.

Now: the kept verdict holds the player only where there is a hold to keep him at (policy_quest
``may_leave_hold``: QUEST_34 has none, so the board's own verdict decides), and the final source's wait is
made once per newly surveyed cell (a stationary HOLD row of reasons.py).  The sweep goes on.

Recorded: tests/fixtures/n1b-425-q34-final-source-1201 (tests/extract_n1b_425_q34_final_source_1201_fixture.py):
the town-arrival checkpoint, the plan record and the remembered maps the process left, the third run's boards
(217530-218419), its ~f skill list and its decisions.

DECLARED CONSTRUCTED: the policy is restored as a restart restores it, with two changes: the plan record's
turn is set to the third run's first board (it was written at 217958, inside that run, with the same plan
state), and the fundraising return the arrival checkpoint still held is dropped (the town visit between the
arrival and the quest settled it; the replay has no town boards).  The boards are fed in order as recorded
(the keys do not move the player); the run before the fix reproduces the recorded reasons board for board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import pickle
import tempfile
import unittest
from pathlib import Path

from hengbot import reasons
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-425-q34-final-source-1201"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 34
CLEARED = "quest-strategy:final-source-cleared"
SWEEP = "quest-strategy:placement-sweep"
FIRST_CLEARED_TURN = 217958


def restarted(scratch: Path) -> HengbotPolicy:
    deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    held = pickle.loads(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
    held["turn"] = CASE["boards"][0]["turn"]
    (scratch / "quest-plan.pkl").write_bytes(pickle.dumps(held))
    (scratch / "map-memory.pkl").write_bytes(lzma.decompress((FIXTURE / "map-memory.pkl.xz").read_bytes()))
    deciding._quest_plan_record_path = scratch / "quest-plan.pkl"
    deciding._map_memory_record_path = scratch / "map-memory.pkl"
    deciding._sweep_kill_record_path = scratch / "sweep-kills.json"
    for mark in ("_quest_plan_record_read", "_sweep_kill_record_read", "_map_memory_record_read"):
        deciding.__dict__.pop(mark, None)
    deciding._fundraising_purpose_record = None
    deciding._skill_exp_request_inflight = True
    deciding.consume_skill_knowledge(copy.deepcopy(CASE["knowledge"]))
    return deciding


def replay():
    with tempfile.TemporaryDirectory() as scratch:
        deciding = restarted(Path(scratch))
        rows = []
        for raw in CASE["boards"]:
            snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
            key = str(deciding.choose_key(snapshot))
            deciding.confirm_key_posted(key)
            rows.append((raw["turn"], (raw["player"]["y"], raw["player"]["x"]), key, deciding.last_reason))
        return rows


class TheRecordingTest(unittest.TestCase):

    def test_the_final_sources_wait_repeated_with_the_quest_open(self):
        reasons_seen = [row["reason"] for row in CASE["recorded"]]
        self.assertEqual(reasons_seen[-1], "loop-detected")
        cleared = [row for row in CASE["recorded"] if row["reason"] == CLEARED]
        self.assertGreaterEqual(len(cleared), 29)
        self.assertEqual({tuple(row["position"]) for row in cleared}, {(5, 14)})
        last = CASE["boards"][-1]
        quest = next(quest for quest in last["progress"]["quests"] if quest["id"] == QUEST)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # taken, KILL_ALL, not completed
        self.assertEqual(last["visible_monsters"] + last["detected_monsters"], [])


class ReplayTest(unittest.TestCase):

    def test_the_sweep_goes_on_after_the_final_source_is_seen_empty(self):
        rows = replay()
        after = [row for row in rows if row[0] >= FIRST_CLEARED_TURN]
        self.assertTrue(after)
        # Never the wait again on a cell already surveyed: at most one, then the sweep moves.
        self.assertLessEqual(sum(1 for row in rows if row[3] == CLEARED), 1, rows)
        self.assertEqual({row[3] for row in after}, {SWEEP}, after[:5])
        self.assertTrue(all(row[2] in "12346789" for row in after), after[:5])

    def test_the_final_sources_wait_is_a_registered_one_wait(self):
        self.assertTrue(reasons.stationary(CLEARED))


if __name__ == "__main__":
    unittest.main()
