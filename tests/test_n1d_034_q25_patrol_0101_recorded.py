"""Quest 25 on n1-d life-034 (2027-01-01 08:22): the patrol's rounds counted rooms behind closed doors as looked at, recorded.

n1-d life-034 (Magic-Eater Lv40, Zombie, build bot-f872dd6dc) on Quest 25 『幽霊屋敷』, every phase of
the plan over (battle phase 11), the quest still TAKEN (KILL_ALL).  The kill lines and the battle
record hold every roster race dead but one Nexus quylthulg (480: NEVER_MOVE, INVISIBLE, EMPTY_MIND,
not evil).

 * Turn 3813586 showed it (monster index 9) on its own cell [9,13]; at 3813593 「ネクサス・クイルスルグが
   瞬時に消えた。」 (BLINK: up to 10 cells, no line of sight needed) and no board showed it again.
 * The character has no absorbed Rod of Detection: the patrol's five detections were the Staff of
   Detect Evil ('mAp'), which never shows it.
 * The five rounds walked the hall and the corridors.  Two rooms south of the hall -- [11..13,4..8]
   and [11..13,10..12], their doors [10,6] and [10,11] closed -- were never opened: every cell within
   4 steps of a stand counted as covered, walls and doors or not.  (The third, [11..13,14..16], has
   its door [10,15] open: the walk through the hall did look into it.)

The fix (kill_all_patrol ``_looked_at``): a cell is looked at when the player would see a monster on
it; ``_sealed_ground_key``: known ground no walk reaches is opened with Stone to Mud before the round
ends.

Recorded: tests/fixtures/n1d-034-q25-patrol-0101.json.gz
(tests/extract_n1d_034_q25_patrol_0101_fixture.py).  A fresh policy restores the battle record through
the real path and decides the recorded boards in order through the public ``choose_key``.

DECLARED RECONSTRUCTED: the remembered magic-eater lists are the stop's (policy-state.json), and the
battle record's turn is set to the first replayed board's.
DECLARED CONSTRUCTED (``_Walk``): the boards after the stop board: the recorded stop board with the
player moved by the walk's keys, the door an 'o' names opened, the wall a melt names turned to floor.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import ConservativePolicy  # first: the plan modules import in a cycle alone
from hengbot import kill_all_patrol, quest25_battle as battle, sealed_pocket
from hengbot.me_absorbed_substitutes import CAST_SUFFIX
from hengbot.model import Position, parse_snapshot
from tests.support import q25_house as q25

with gzip.open(Path(__file__).with_name("fixtures") / "n1d-034-q25-patrol-0101.json.gz",
               "rt", encoding="utf-8") as _stream:
    CASE = json.load(_stream)

SEEN, BLINKED = 3813586, 3813593
PATROL, STOP = 3819668, 3823772
QUYL, QUYL_INDEX = 480, 9
SOUTH_ROOMS = {"west": ((11, 14), (4, 9)), "middle": ((11, 14), (10, 13)), "right": ((11, 14), (14, 17))}
CLOSED_ROOMS = {(10, 6): SOUTH_ROOMS["west"], (10, 11): SOUTH_ROOMS["middle"]}   # closed door -> room
POCKET, POCKET_WALL, POCKET_STAND = {(7, 4), (8, 3), (8, 4)}, (9, 3), (10, 2)
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1),
         "8": (-1, 0), "9": (-1, 1)}
MELT = kill_all_patrol.REASON + ":melt-sealed" + CAST_SUFFIX


def board(turn):
    return copy.deepcopy(next(raw for raw in CASE["boards"] if raw["turn"] == turn))


def recorded(first, last):
    return [row for row in CASE["decisions"] if first <= row["turn"] <= last]


def in_room(cell, room):
    (y0, y1), (x0, x1) = room
    return y0 <= cell[0] < y1 and x0 <= cell[1] < x1


def lists():
    return {kind: (turn, tuple(rows)) for kind, (turn, rows) in CASE["device_lists"].items()}


def decide(policy, raw):
    return policy.choose_key(parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge))


class _Replay(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def policy(self, first):
        record = dict(CASE["battle_record"], turn=first["turn"])   # DECLARED (module note)
        (self.directory / "q25-battle.json").write_text(json.dumps(record), encoding="utf-8")
        policy = ConservativePolicy(monrace_knowledge=q25.RACES, quest_knowledge=q25.QUESTS,
                                    quest_strategies=q25.STRATEGIES)
        policy._q25_battle_record_path = self.directory / "q25-battle.json"
        policy._warning_cell_record_path = self.directory / "warning-cells.json"
        snapshot = parse_snapshot(copy.deepcopy(first), policy._monrace_knowledge)
        policy.prime(snapshot)
        policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
        policy._me_device_lists = lists()
        return policy

    def replay(self):
        """(policy, [(turn, reason, key)]) of every recorded board of the patrol, the stop included."""
        policy, decided = self.policy(board(PATROL)), []
        for raw in CASE["boards"]:
            if raw["turn"] >= PATROL:
                key = decide(policy, raw)
                decided.append((raw["turn"], policy.last_reason, key))
        return policy, decided


class _Walk:
    """DECLARED CONSTRUCTED (module note): the stop board walked on by the policy's own keys."""

    def __init__(self, policy, raw):
        self.policy, self.raw = policy, raw
        self.cells, self.rows = [], []

    def _index(self, terrain_key):
        row, palette = q25._palette_row(terrain_key), self.raw["grid_map"]["palette"]
        if row not in palette:
            palette.append(row)
        return palette.index(row)

    def terrain(self, cell, terrain_key):
        """The cell's run split so that it alone gets the terrain."""
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a door the policy opened, a wall it melted (module note)
        index, runs = self._index(terrain_key), []
        for y, x, length, kind in self.raw["grid_map"]["runs"]:
            if y != cell[0] or not x <= cell[1] < x + length:
                runs.append([y, x, length, kind])
                continue
            if cell[1] > x:
                runs.append([y, x, cell[1] - x, kind])
            runs.append([y, cell[1], 1, index])
            if cell[1] + 1 < x + length:
                runs.append([y, cell[1] + 1, x + length - cell[1] - 1, kind])
        self.raw["grid_map"]["runs"] = runs

    def run(self, limit, until=lambda reason: False):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the stop board walked on by the policy's own keys
        player = self.raw["player"]
        for _ in range(limit):
            key = decide(self.policy, self.raw)
            reason = self.policy.last_reason
            self.policy.confirm_key_posted(key)
            here = (player["y"], player["x"])
            self.cells.append(here)
            self.rows.append((here, reason, key))
            self.raw["turn"] += 10
            self.raw["messages"] = []
            if until(reason):
                break
            step = STEPS.get(key[-1:])
            if step is None or reason not in {kill_all_patrol.WALK_REASON, MELT}:
                continue
            ahead = (here[0] + step[0], here[1] + step[1])
            if reason == MELT:
                self.terrain(ahead, "FLOOR")
                self.raw["messages"] = ["壁が溶けて泥になった！"]
            elif key[0] == "o":
                self.terrain(ahead, "OPEN_DOOR")
            elif len(key) == 1:
                player["y"], player["x"] = ahead
        return self.rows


class TheRecordingTest(_Replay):
    def test_one_quylthulg_blinked_away_and_is_left(self):
        shown = [(row["index"], row["race_id"], row["y"], row["x"]) for row in board(SEEN)["visible_monsters"]]
        self.assertEqual(shown, [(QUYL_INDEX, QUYL, 9, 13)])
        self.assertIn("ネクサス・クイルスルグが瞬時に消えた。", board(BLINKED)["messages"])
        after = {row["race_id"] for raw in CASE["boards"] if raw["turn"] >= BLINKED
                 for row in (*raw["visible_monsters"], *raw["detected_monsters"])}
        self.assertNotIn(QUYL, after)
        kills = dict(map(tuple, CASE["battle_record"]["battle"]["kills"]["dict"]))
        self.assertEqual(kills[QUYL], 1)   # of two
        self.assertEqual(CASE["battle_record"]["battle"]["phase"], len(battle.PHASES))
        quest = next(row for row in board(STOP)["progress"]["quests"] if row["id"] == 25)
        self.assertEqual((quest["status"], quest["type"]), (1, 6))   # TAKEN, KILL_ALL

    def test_the_rounds_never_entered_the_south_rooms(self):
        rows = recorded(PATROL, STOP)
        self.assertEqual({row["key"] for row in rows if "detect" in row["reason"]}, {"mAp"})
        self.assertEqual(sum("detect" in row["reason"] for row in rows), kill_all_patrol.ROUNDS)
        cells = {(row["position"]["y"], row["position"]["x"]) for row in rows}
        for name, room in SOUTH_ROOMS.items():
            self.assertFalse([cell for cell in cells if in_room(cell, room)], name)
        policy = self.policy(board(STOP))
        for turn in (PATROL, STOP):
            snapshot = parse_snapshot(board(turn), policy._monrace_knowledge)
            for door in CLOSED_ROOMS:
                self.assertTrue(snapshot.grid_at(Position(*door)).is_closed_door, (turn, door))
        self.assertEqual((rows[-1]["reason"], rows[-1]["key"]), (kill_all_patrol.STOP_REASON, "5"))


class TheRoundTest(_Replay):
    def test_the_recorded_boards_never_end_the_rounds(self):
        """Revert-proof: with the cover through walls the stop board ends the fifth round."""
        policy, decided = self.replay()
        self.assertNotIn(kill_all_patrol.STOP_REASON, {reason for _turn, reason, _key in decided})
        self.assertEqual(decided[-1][:2], (STOP, kill_all_patrol.WALK_REASON))
        looked = policy._kill_all_patrol.looked
        for door, room in CLOSED_ROOMS.items():
            self.assertFalse([cell for cell in looked if in_room(cell, room)], door)

    def test_from_the_stop_board_the_round_looks_into_every_room_then_melts_the_pocket(self):
        raw = board(STOP)
        walk = _Walk(self.policy(raw), raw)
        rows = walk.run(400, until=lambda reason: reason == MELT)
        for name, room in SOUTH_ROOMS.items():
            (y0, y1), (x0, x1) = room
            self.assertLessEqual({(y, x) for y in range(y0, y1) for x in range(x0, x1)},
                                 walk.policy._kill_all_patrol.looked, name)
        here, reason, key = rows[-1]
        self.assertEqual((here, reason), (POCKET_STAND, MELT))
        self.assertEqual(STEPS[key[-1]], (POCKET_WALL[0] - here[0], POCKET_WALL[1] - here[1]))
        self.assertEqual(walk.policy._kill_all_patrol.round, 0)

    def test_the_melted_pocket_is_looked_into_and_the_stop_comes_after_the_rounds(self):
        raw = board(STOP)
        walk = _Walk(self.policy(raw), raw)
        rows = walk.run(3000, until=lambda reason: reason == kill_all_patrol.STOP_REASON)
        self.assertEqual(rows[-1][1:], (kill_all_patrol.STOP_REASON, "5"))
        self.assertEqual([here for here, reason, _key in rows if reason == MELT], [POCKET_STAND])
        self.assertLessEqual(POCKET, walk.policy._kill_all_patrol.looked)

    def test_without_stone_to_mud_the_rounds_still_end(self):
        """DECLARED CONSTRUCTED: the remembered device lists without Stone to Mud."""
        raw = board(STOP)
        policy = self.policy(raw)
        policy._me_device_lists = {
            kind: (turn, tuple(row for row in rows if row["name"] != "岩石溶解"))
            for kind, (turn, rows) in policy._me_device_lists.items()}
        snapshot = parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)
        self.assertFalse(sealed_pocket.can_melt(policy, snapshot))
        walk = _Walk(policy, raw)
        rows = walk.run(3000, until=lambda reason: reason == kill_all_patrol.STOP_REASON)
        self.assertEqual(rows[-1][1:], (kill_all_patrol.STOP_REASON, "5"))
        self.assertNotIn(MELT, {reason for _here, reason, _key in rows})

    def test_an_old_checkpoints_cover_is_not_a_look(self):
        """A patrol saved with the cover through walls (``covered``) looks at the floor again."""
        raw = board(STOP)
        policy = self.policy(raw)
        snapshot = parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)
        patrol = kill_all_patrol.Patrol(tuple(snapshot.floor_key), round=kill_all_patrol.ROUNDS - 1,
                                        detected_round=kill_all_patrol.ROUNDS - 1)
        del patrol.looked
        patrol.covered = {(y, x) for y in range(15) for x in range(31)}
        policy._kill_all_patrol = patrol
        decide(policy, raw)
        self.assertEqual(policy.last_reason, kill_all_patrol.WALK_REASON)


class TheLookTest(_Replay):
    def test_a_closed_door_and_a_wall_end_the_look(self):
        """From the hall cell above the middle room's door, the door and the room are not looked at.
        DECLARED CONSTRUCTED: the stop board with the player on that hall cell."""
        raw = board(STOP)
        policy = self.policy(raw)
        raw["player"]["y"], raw["player"]["x"] = 9, 11
        snapshot = parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)
        self.assertTrue(snapshot.grid_at(Position(10, 11)).is_closed_door)
        looked = kill_all_patrol._looked_at(snapshot)
        self.assertIn((9, 11), looked)
        self.assertIn((8, 11), looked)
        self.assertNotIn((10, 11), looked)
        self.assertFalse([cell for cell in looked if in_room(cell, SOUTH_ROOMS["middle"])])


if __name__ == "__main__":
    unittest.main()
