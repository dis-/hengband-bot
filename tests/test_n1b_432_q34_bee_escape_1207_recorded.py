"""Quest 34 on n1-b life-432 (2026-12-07 12:36-12:38): the placement sweep held '5' after the bee left the house.

The chain (Klackon Magic-Eater, a new life; every new life takes Q34, owner 2026-11-28): the approved opening
route opened the lower-left door [11,2] to the outer corridor (OPEN_DOOR from 199185 on) and nothing closed it.
The killer bee (race 174, mobile) walked out through it: first seen in the corridor at [2,1] on 205345, and
every later fight was at [3,1]/[3,2].  The placement sweep searched only ``final_search_area`` (the rooms; "the
mobile target cannot open doors"), so it never looked in the corridor; its rounds ran out with the quest open,
the floor exploration had no frontier left, and policy_quest answered
``quest:blocked:placement-sweep-exhausted`` '5' on every board from 208472 on until loop-detected -- three
times, and the server replaced the character.

Now: the sweep also walks the cells the target reaches through a door open on the board
(quest_final_room.final_escape_area), after the rooms; a sweep with nothing left hands the floor to the
KILL_ALL patrol (owner 2026-11-13) instead of the WAIT, and a patrol whose rounds are spent gives the quest up
(quest_sweep_end.give_up_key, as the room sweep's floors do) instead of its named stop.

Recorded: tests/fixtures/n1b-432-q34-bee-escape-1207 (tests/extract_n1b_432_q34_bee_escape_1207_fixture.py):
the town-arrival checkpoint, the first run's Q34 boards (198867-209007), its ~f skill lists and decisions.
The boards are fed in order as recorded (the keys do not move the player); the run before the fix reproduces
the recorded blocked boards.

DECLARED CONSTRUCTED (the two hand-off tests): on the first recorded blocked board (208472) with the replayed
policy, HP is restored to the maximum and the turn moved 5000 on (the unseen-attacker area of the bee's last
stings no longer vetoes every walk), every battlefield cell is marked surveyed with the sweep at its last
round and the floor exploration answers nothing -- the state the recorded run reached; then the patrol's
memory is set to its last round with everything covered.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import pickle
import tempfile
import unittest
from pathlib import Path

from hengbot import kill_all_patrol, quest_sweep_end
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import Position, parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.quest_final_room import final_escape_area, final_search_area

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-432-q34-bee-escape-1207"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 34
EXHAUSTED = "quest:blocked:placement-sweep-exhausted"
SWEEP = "quest-strategy:placement-sweep"
FIRST_BLOCKED_TURN = 208472
GIVE_UP_REASONS = {quest_sweep_end.GIVE_UP_RECALL_REASON, quest_sweep_end.GIVE_UP_STAIRS_REASON,
                   quest_sweep_end.GIVE_UP_WALK_REASON}


def _decide(deciding, raw):
    snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return key, deciding.last_reason, snapshot


def restarted(scratch: Path) -> HengbotPolicy:
    """The town-arrival checkpoint restored as a restart restores it, its ~f skill list answered."""
    deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    deciding._quest_plan_record_path = scratch / "quest-plan.pkl"
    deciding._map_memory_record_path = scratch / "map-memory.pkl"
    deciding._sweep_kill_record_path = scratch / "sweep-kills.json"
    for mark in ("_quest_plan_record_read", "_sweep_kill_record_read", "_map_memory_record_read"):
        deciding.__dict__.pop(mark, None)
    deciding._skill_exp_request_inflight = True
    deciding.consume_skill_knowledge(copy.deepcopy(CASE["knowledge"]))
    return deciding


def replay(scratch: Path):
    """The rows of the replayed run and the pickled policy just before the first recorded blocked board."""
    deciding = restarted(scratch)
    later = {record["turn"]: record for record in CASE["later_knowledge"]}
    rows, before_blocked, last = [], None, None
    for raw in CASE["boards"]:
        if raw["turn"] == FIRST_BLOCKED_TURN:
            before_blocked = pickle.dumps(deciding)
        key, reason, last = _decide(deciding, raw)
        rows.append((raw["turn"], last.player.position, key, reason))
        if raw["turn"] in later and deciding._skill_exp_request_inflight:
            deciding.consume_skill_knowledge(copy.deepcopy(later[raw["turn"]]))
    return rows, before_blocked, deciding, last


class N1b432Q34BeeEscapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._scratch = tempfile.TemporaryDirectory()
        cls.rows, cls.before_blocked, cls.deciding, cls.last = replay(Path(cls._scratch.name))

    @classmethod
    def tearDownClass(cls):
        cls._scratch.cleanup()

    def test_recording_held_the_exhausted_sweep(self):
        held = [row["turn"] for row in CASE["recorded"] if row["reason"] == EXHAUSTED]
        self.assertEqual(FIRST_BLOCKED_TURN, held[0])
        self.assertTrue(all(row["key"] == "5" for row in CASE["recorded"] if row["reason"] == EXHAUSTED))

    def test_no_board_holds_the_exhausted_sweep(self):
        self.assertEqual([], [row for row in self.rows if row[3] == EXHAUSTED])

    def test_sweep_walks_the_corridor_the_bee_escaped_to(self):
        plan = self.deciding.approved_quest_strategy(QUEST).engagement_plan
        terrain = self.deciding._quest_knowledge[QUEST].battlefield.terrain
        escaped = final_escape_area(terrain, plan, self.last)
        self.assertIn(Position(2, 1), escaped)              # where the bee was first seen outside
        self.assertNotIn(Position(2, 1), final_search_area(terrain, plan))
        # The corridor's column down to the open door [11,2]: no route to a room passes it (the route
        # from the entry crosses row 1 only), so only a sweep of the escaped cells walks it.
        column = {Position(y, 1) for y in range(3, 12)}
        self.assertTrue(column <= escaped)
        swept_column = [row for row in self.rows if row[3] == SWEEP and row[1] in column]
        self.assertTrue(swept_column, "the sweep never walked the open corridor")

    def _exhausted(self):
        deciding = pickle.loads(self.before_blocked)
        raw = copy.deepcopy(next(board for board in CASE["boards"] if board["turn"] == FIRST_BLOCKED_TURN))
        raw["player"]["hp"] = raw["player"]["max_hp"]
        raw["turn"] += 5000
        plan = deciding.approved_quest_strategy(QUEST).engagement_plan
        cells = {Position(y, x) for (y, x) in deciding._quest_knowledge[QUEST].battlefield.terrain}
        deciding._quest_strategy_surveyed_placements[QUEST] = set(cells)
        deciding._quest_strategy_sweep_rounds[QUEST] = int(plan.get("max_sweep_rounds", 3)) - 1
        deciding._explore_step = lambda snapshot: None
        return deciding, raw, cells

    def test_spent_sweep_hands_the_floor_to_the_patrol(self):
        deciding, raw, _cells = self._exhausted()
        key, reason, _ = _decide(deciding, raw)
        self.assertEqual(kill_all_patrol.WALK_REASON, reason)
        self.assertNotEqual("5", key)

    def test_spent_patrol_gives_the_quest_up(self):
        deciding, raw, cells = self._exhausted()
        _decide(deciding, raw)
        patrol = deciding._kill_all_patrol
        patrol.round = patrol.detected_round = kill_all_patrol.ROUNDS - 1
        patrol.targets = {}
        patrol.covered = {(y, x) for y in range(-2, 30) for x in range(-2, 40)}
        raw["turn"] += 10
        key, reason, _ = _decide(deciding, raw)
        self.assertIn(reason, GIVE_UP_REASONS)
        self.assertNotEqual("5", key)


if __name__ == "__main__":
    unittest.main()
