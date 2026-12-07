"""n1-c life-232: the Quest 33 patrol walked to two targets in turn between [7,59] and [8,60] (2026-12-07).

n1-c life-232 (Zombie Magic-Eater CL 46, HP 924/924, telepathy, light radius 3) on Quest 33
『クローン地獄』 (floor (0, 45, 33), KILL_ALL), the room sweep's walk over (every decision of the
capture is the KILL_ALL patrol's, kill_all_patrol), was stopped with ``loop-detected`` at 23:42:14
("navigation exhausted at floor=(0, 45, 33) turn=4428102").

 * From [8,60] the patrol shot a hostile at [9,67] (``UCz@9,67``, turn 4427234, the compact
   decisions); no board showed a monster there since, and the patrol kept the cell
   (``_remember``: forgotten only when reached empty).
 * From [8,60] (only there) the board showed two Ultimate Dungeon Cleaners (race 451, asleep,
   EMPTY_MIND: telepathy does not show them) at [14,76] and [15,76].  The walk took the hostiles
   on the board first: from [8,60] the remembered walk to them ('7', north round the centre and
   east along the corridor of row 14); from [7,59] (no Cleaner on the board) the walk to the
   remembered [9,67] ('3', back to [8,60]).
 * The pair alternated; the ping-pong guard's escalation read a Teleport scroll
   (``livelock:teleport-explore`` 'rl', 4427261, 4427442, 4427806), the walk came back the same
   way from the landing each time, until the driver's navigation-exhausted stop.  HP never moved.

The fix (kill_all_patrol ``_hunt_remembered``): the cells of the hostiles on the board and the
remembered ones are one list, the nearest walked to first: [9,67] from both cells.  From [8,60]
the walk goes on east to it; reached empty the cell is forgotten and the Cleaners are walked to.  A target whose walk keeps coming back onto its own
trail is written off for the floor after ``ROUNDS`` returns (``_walked_back``, supervisor
2026-12-07): the patrol goes on to the others, and with nothing left to its detection and rounds,
whose end gives the quest up (quest_sweep_end ``give_up_key``).

Recorded (tests/fixtures/n1c-232-q33-patrol-loop-1207.json.gz, see
tests/extract_n1c_232_q33_patrol_loop_1207_fixture.py): the boards of 4427780-4427809 and
4428073-4428102, the last 126 decision rows, the compact last 300 decisions, and from the 23:42:11
policy summary the remembered terrain and the engagement claims.

DECLARED RECONSTRUCTED: (1) the room sweep's verdict (quest_room_sweep ``_walk_over``) is not in
the capture (its records quest-plan.pkl and sweep-kills.json are not captured): it is set True, as
every decision of the capture was the patrol's.  (2) The patrol's memory (``_kill_all_patrol``) is
not in the summary: the cell [9,67] of the last shot is entered as a remembered target (index
``STALE``) on the first replayed board.  With (1) and (2) the parent replays the recorded keys of
every board of the fixture (``ParentChainTest``).
DECLARED CONSTRUCTED: ``ForgottenTest`` moves the player of the [8,60] board to [8,66], beside
[9,67], with no monster on the board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import kill_all_patrol, quest_room_sweep, quest_sweep_end
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-232-q33-patrol-loop-1207.json.gz"
QUEST = 33
CLEANER = 451
CLEANERS = {2: (15, 76), 24: (14, 76)}
STALE = 999                   # DECLARED RECONSTRUCTED (2): the remembered hostile's index
STALE_CELL = (9, 67)
SHOT = 4427234                # the compact row of the shot 'UCz@9,67' from [8,60]
WEST, EAST = (7, 59), (8, 60)
FIRST_LAP = (4427791, 4427795, 4427798, 4427802)   # [7,59], [8,60], [7,59], [8,60]
LAST_LAP = (4428084, 4428088, 4428092, 4428096)
STOP_TURN = 4428102
GAME_TURNS_A_STEP = 3
GIVE_UP_REASONS = (quest_sweep_end.GIVE_UP_RECALL_REASON, quest_sweep_end.GIVE_UP_STAIRS_REASON,
                   quest_sweep_end.GIVE_UP_WALK_REASON, quest_sweep_end.GIVE_UP_WAIT_REASON)

with gzip.open(FIXTURE, "rt", encoding="utf-8") as _stream:
    CASE = json.load(_stream)
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def raw_board(turn):
    return copy.deepcopy(next(raw for raw in CASE["boards"] if raw["turn"] == turn))


def snapshot_of(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


class _Replay(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        # DECLARED RECONSTRUCTED (1): the sweep's walk is over, the patrol owns the floor.
        patcher = mock.patch.object(quest_room_sweep, "_walk_over", lambda *_args, **_kwargs: True)
        patcher.start()
        self.addCleanup(patcher.stop)
        policy = _policy(Path(directory.name), MONRACE)
        first = snapshot_of(CASE["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy.prime(first)
        terrain = CASE["terrain"]
        for name in ("floor", "wall", "door", "rubble", "known", "marked"):
            getattr(policy, f"_remembered_{name}_t").update(tuple(cell) for cell in terrain[f"{name}_t"])
        policy._remembered_upstairs.update(Position(*cell) for cell in terrain["upstairs"])
        claims = {Position(*cell) for cell in CASE["engagement_avoid_cells"]}
        policy._engagement_avoid_cells.update(claims)
        policy._engagement_owned_avoid_cells.update(claims)
        self.policy = policy
        self.remembered = False

    def decide(self, raw):
        snapshot = snapshot_of(raw)
        if not self.remembered:
            # DECLARED RECONSTRUCTED (2): the patrol's remembered cell of the last shot.
            patrol = kill_all_patrol.Patrol(tuple(snapshot.floor_key))
            patrol.targets[STALE] = STALE_CELL
            self.policy._kill_all_patrol = patrol
            self.remembered = True
        key = str(self.policy.choose_key(snapshot))
        self.policy.confirm_key_posted(key)
        return key, self.policy.last_reason

    def replay(self, last):
        """[(turn, cell, reason, key)] of the recorded boards up to ``last``, in order."""
        rows = []
        for raw in CASE["boards"]:
            if raw["turn"] > last:
                break
            key, reason = self.decide(raw)
            rows.append((raw["turn"], (raw["player"]["y"], raw["player"]["x"]), reason, key))
        return rows

    @property
    def patrol(self):
        return self.policy._kill_all_patrol


class TheRecordingTest(unittest.TestCase):
    def test_the_quest_is_open_and_the_floor_the_patrols(self):
        stop = next(raw for raw in CASE["boards"] if raw["turn"] == STOP_TURN)
        quest = next(row for row in stop["progress"]["quests"] if row["id"] == QUEST)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # TAKEN, KILL_ALL
        self.assertEqual(tuple(stop["floor"][name] for name in ("dungeon_id", "level", "quest_id")),
                         (0, 45, QUEST))
        reasons = {row["reason"] for row in CASE["compact"]}
        self.assertIn(kill_all_patrol.HUNT_REASON, reasons)
        self.assertFalse({reason for reason in reasons if reason.startswith("quest-strategy:sweep")})

    def test_the_shot_at_the_remembered_cell(self):
        row = next(row for row in CASE["compact"] if row["turn"] == SHOT)
        self.assertEqual((tuple(row["position"]), row["key"]), (EAST, "UCz@9,67"))
        for raw in CASE["boards"]:
            shown = [(m["y"], m["x"]) for m in (*raw["visible_monsters"], *raw["detected_monsters"])]
            self.assertNotIn(STALE_CELL, shown)

    def test_the_cleaners_show_only_from_the_east_cell(self):
        for raw in CASE["boards"]:
            shown = {m["index"]: (m["race_id"], (m["y"], m["x"]), m["asleep"])
                     for m in raw["visible_monsters"]}
            here = (raw["player"]["y"], raw["player"]["x"])
            if here == EAST:
                self.assertEqual(shown, {index: (CLEANER, cell, True) for index, cell in CLEANERS.items()})
            else:
                self.assertEqual(shown, {})
            self.assertEqual(raw["detected_monsters"], [])
        self.assertIn("EMPTY_MIND", MONRACE[CLEANER].flags)

    def test_the_recorded_alternation_and_its_teleports(self):
        by_turn = {row["turn"]: (tuple(row["position"]), row["reason"], row["key"]) for row in CASE["compact"]}
        for turns in (FIRST_LAP, LAST_LAP):
            self.assertEqual([by_turn[turn] for turn in turns],
                             [(WEST, kill_all_patrol.HUNT_REASON, "3"), (EAST, kill_all_patrol.HUNT_REASON, "7")] * 2)
        teleports = [turn for turn, (_cell, reason, _key) in by_turn.items()
                     if reason == "livelock:teleport-explore"]
        self.assertEqual(sorted(teleports), [4427261, 4427442, 4427806])
        self.assertEqual({row["hp"] for row in CASE["compact"] if row["turn"] >= 4427442}, {924})


class ParentChainTest(_Replay):
    """The reconstruction stands: the replay decides the recorded boards' keys (but for the [8,60]
    boards, which the fix changes) and the walk's keys hold the patrol's reason."""

    def test_the_boards_into_the_alternation(self):
        recorded = {row["turn"]: (row["reason"], row["key"]) for row in CASE["decisions"]}
        for turn, cell, reason, key in self.replay(4427791):
            if turn in recorded:
                self.assertEqual((reason, key), recorded[turn], (turn, cell))
        self.assertEqual(self.patrol.targets[STALE], STALE_CELL)


class TheHuntTest(_Replay):
    def test_from_the_east_cell_the_walk_keeps_to_the_remembered_target(self):
        """Revert-proof: before the fix the [8,60] board walked to the Cleaners on the board ('7',
        back to [7,59]), the [7,59] board to [9,67] ('3')."""
        rows = {turn: (cell, reason, key) for turn, cell, reason, key in self.replay(4427802)}
        self.assertEqual(rows[4427791], (WEST, kill_all_patrol.HUNT_REASON, "3"))
        self.assertEqual(rows[4427795], (EAST, kill_all_patrol.HUNT_REASON, "6"))
        self.assertEqual(rows[4427802], (EAST, kill_all_patrol.HUNT_REASON, "6"))
        self.assertEqual(self.patrol.hunting, STALE)
        # The Cleaners are remembered too, one list with the cell of the shot.
        self.assertEqual({index: self.patrol.targets[index] for index in CLEANERS}, CLEANERS)

    def test_the_recorded_boards_never_read_the_teleport(self):
        """The recorded boards stand the player back on [7,59] and [8,60] again and again (as the
        parent walked him); the walk to [9,67] comes back onto its trail on them, is written off
        after ``ROUNDS`` returns, and the Cleaners are walked to -- every board the patrol's walk,
        none the livelock teleport (recorded 'rl' on 4427806)."""
        rows = self.replay(STOP_TURN)
        for turn, cell, reason, _key in rows:
            self.assertEqual(reason, kill_all_patrol.HUNT_REASON, (turn, cell))
        self.assertEqual(self.patrol.written_off, {STALE: -1})
        self.assertIn(self.patrol.hunting, CLEANERS)


class ForgottenTest(_Replay):
    def test_reached_empty_the_cell_is_forgotten_and_the_cleaners_are_walked_to(self):
        self.replay(4427795)
        raw = raw_board(4427798)
        # DECLARED CONSTRUCTED: the player beside [9,67], nothing on the board.
        raw["player"]["y"], raw["player"]["x"] = 8, 66
        raw["visible_monsters"], raw["detected_monsters"] = [], []
        raw["turn"] += GAME_TURNS_A_STEP
        _key, reason = self.decide(raw)
        self.assertNotIn(STALE, self.patrol.targets)
        self.assertEqual(reason, kill_all_patrol.HUNT_REASON)
        self.assertIn(self.patrol.hunting, CLEANERS)


class WriteOffTest(_Replay):
    def _back_and_forth(self, count):
        """The [7,59] and [8,60] boards in turn (a walk that comes back, as two answers taking turns
        did): [(cell, reason, key, hunting)]."""
        self.replay(4427787)
        rows, turn = [], 4427787
        for step in range(count):
            raw = raw_board(FIRST_LAP[step % 2])
            turn += GAME_TURNS_A_STEP
            raw["turn"] = turn
            key, reason = self.decide(raw)
            rows.append(((raw["player"]["y"], raw["player"]["x"]), reason, key, self.patrol.hunting))
        return rows

    def test_a_target_walked_back_to_rounds_times_is_written_off(self):
        rows = self._back_and_forth(2 + kill_all_patrol.ROUNDS)
        self.assertTrue(all(hunting == STALE for _cell, _reason, _key, hunting in rows[:-1]), rows)
        self.assertEqual(self.patrol.written_off, {STALE: -1})
        self.assertNotIn(STALE, self.patrol.targets)
        # The patrol goes on to the remaining targets.
        _cell, reason, _key, hunting = rows[-1]
        self.assertEqual(reason, kill_all_patrol.HUNT_REASON)
        self.assertIn(hunting, CLEANERS)

    def test_a_written_off_hostile_shown_again_is_no_target(self):
        """A written-off index shown again with its race is passed; with another race (the index
        reused by a new monster) it is a target."""
        patrol = kill_all_patrol.Patrol((0, 45, QUEST))
        patrol.written_off = {2: CLEANER, 24: -1}
        snapshot = snapshot_of(raw_board(4427795))
        kill_all_patrol._remember(patrol, snapshot, list(snapshot.visible_monsters))
        self.assertEqual(patrol.targets, {24: CLEANERS[24]})

    def test_nothing_left_the_rounds_end_gives_the_quest_up(self):
        """With every target written off and the rounds spent, the patrol's named stop hands the
        floor to the existing leave (quest_sweep_end ``give_up_key``), not to a teleport."""
        self.replay(4427787)
        patrol = self.patrol
        patrol.targets.clear()
        patrol.written_off.update({STALE: -1, **{index: CLEANER for index in CLEANERS}})
        patrol.round = kill_all_patrol.ROUNDS - 1
        patrol.detected_round = patrol.round
        raw = raw_board(4427791)
        raw["turn"] += 1000
        with mock.patch.object(kill_all_patrol, "_toward", return_value=None):
            _key, reason = self.decide(raw)
        self.assertIn(reason, GIVE_UP_REASONS)
        self.assertNotEqual(reason, "livelock:teleport-explore")


class RestoredPatrolTest(unittest.TestCase):
    def test_a_patrol_restored_without_the_hunts_memory_gets_it_empty(self):
        patrol = kill_all_patrol.Patrol((0, 45, QUEST))
        for name in ("hunting", "last_cell", "races", "trails", "written_off"):
            delattr(patrol, name)
        kill_all_patrol._patrol_fields(patrol)
        self.assertEqual((patrol.hunting, patrol.last_cell, patrol.races, patrol.trails, patrol.written_off),
                         (None, None, {}, {}, {}))


if __name__ == "__main__":
    unittest.main()
