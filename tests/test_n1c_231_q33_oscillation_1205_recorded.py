"""Quest 33 on n1-c life-231 (2026-12-05 01:31-01:32): the lure and the sweep walked the player back and forth.

The chain (Zombie Magic-Eater Lv46, HP 890/890, telepathy, light radius 3; sweep-kills: every tracked
summoner -- the three Its, Dagons, Bokrugs, Gachapins and Queens):

 * The steps after a summon's disengage (quest_summon_answer ``after_key``) still held two members:
   index 123 and index 84, both shown as 『あやしい影』 (race 964, a shadower) and read as the Shambler
   (race 786, hidden_race: speed +20, vision 40), last on the board at (18,60) on turn 3996123 and at
   (18,57) on turn 3999294 -- 7987 and 4816 game turns before the stop, never shown since.  Both cells
   are trees of the row-18 grove (the quest map); the verdict kept for both was "never comes".
 * 01:29-01:31 (turn 4003844-4004049): the last 好まざる猫『フリージア』 killed, the lure closed on member
   123 to the cells a shot at (18,60) is taken from (``attack_cells`` of a monster built on its last
   cell): 51 cells, the nearest reached by a 53-step walk round by the south corridor and the column
   39 to [14,52], 10 from (18,60) in the dark.
 * On [14,52] (a shooting cell) the lure handed the board on ("the plan's shot takes it": nothing was
   on the board to shoot), and the sweep's walk to its stop 11 ([20,39]) stepped west to [14,51]; there
   the lure stepped back east.  Then [15,52] (lure '9' to [14,53]) and [14,53] (sweep '1' back), until
   the livelock guard stopped the bot at 4004110 (livelock:exhausted).  The same pair had run at
   [21,66]/[20,66] at 4003873-4003894.

Now (quest_summon_answer ``lure_cells``): a member off the board is closed on to where its last cell is
looked at (``_looked_from``, the reading ``_note_group``'s ``_looked_at`` drops a member by), never to
the cells a shot at that cell is taken from.  Here no cell in the light radius has a line into the
trees, so no walk reaches one: both members are left to the plan (``_unreached``, the existing exit) and
the sweep walks on to [20,39] -- one owner of the walk.  A member whose last cell can be looked at is
walked to and dropped from the group on the next board (``LookedForTest``).

Recorded: tests/fixtures/n1c-231-q33-oscillation-1205 (tests/extract_n1c_231_q33_oscillation_1205_fixture.py):
the same process's town-arrival checkpoint (01:13:48), the records the process left at the stop
(quest-plan.pkl, sweep-kills.json, map-memory.pkl), the boards from turn 4004030 to the stop and the
last 400 decisions of the quest visit.

DECLARED CONSTRUCTED: the policy is restored as a restart restores it (the arrival checkpoint with the
records of the stop set to be read on its first board), which is how the halted bot resumes.  A board
decided is the latest recorded board that stood the player on the cell, with its turn set to the stop's
(or later, one step 3 game turns: the record restores only at the same or a later turn) and its messages
cleared.  ``LookedForTest`` moves member 84's last cell onto open floor.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import quest_exposure, quest_plan_base, quest_room_sweep, quest_summon_answer
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import MonsterState, Position, parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-q33-oscillation-1205"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
STOP_TURN = 4004110
SHAMBLER = 786
SHADOWER = 964
MEMBERS = {123: (18, 60), 84: (18, 57)}
STOP_CELL = (15, 52)
# The two pairs of the stop: (lure's cell, sweep's cell).
PAIRS = (((14, 51), (14, 52)), ((15, 52), (14, 53)))
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
GAME_TURNS_A_STEP = 3


def restarted(scratch: Path) -> HengbotPolicy:
    """The arrival policy with the stop's records to restore on its first board (a restart)."""
    deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    (scratch / "map-memory.pkl").write_bytes(lzma.decompress((FIXTURE / "map-memory.pkl.xz").read_bytes()))
    (scratch / "quest-plan.pkl").write_bytes(lzma.decompress((FIXTURE / "quest-plan.pkl.xz").read_bytes()))
    (scratch / "sweep-kills.json").write_text(json.dumps(CASE["sweep_kills"]), encoding="utf-8")
    deciding._quest_plan_record_path = scratch / "quest-plan.pkl"
    deciding._map_memory_record_path = scratch / "map-memory.pkl"
    deciding._sweep_kill_record_path = scratch / "sweep-kills.json"
    for mark in ("_quest_plan_record_read", "_sweep_kill_record_read", "_map_memory_record_read"):
        deciding.__dict__.pop(mark, None)
    return deciding


def board_at(cell, turn=STOP_TURN):
    """DECLARED CONSTRUCTED: the latest recorded board standing the player on ``cell``, at ``turn``;
    None when no recorded board stood him there."""
    found = [raw for raw in CASE["boards"] if (raw["player"]["y"], raw["player"]["x"]) == tuple(cell)]
    if not found:
        return None
    raw = copy.deepcopy(found[-1])
    raw["turn"], raw["messages"] = turn, []
    return raw


def aim(cell, key):
    if key not in STEPS:
        return None
    dy, dx = STEPS[key]
    return (cell[0] + dy, cell[1] + dx)


def decide(deciding, raw):
    snapshot = parse_snapshot(raw, deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return snapshot, key, deciding.last_reason


def decide_once(cell, setup=None):
    """A restart at the stop deciding the recorded board at ``cell``: (snapshot, key, reason, policy)."""
    with tempfile.TemporaryDirectory() as scratch:
        deciding = restarted(Path(scratch))
        if setup is not None:
            setup(deciding)
        snapshot, key, reason = decide(deciding, board_at(cell))
        return snapshot, key, reason, deciding


def walk(count, start=STOP_CELL):
    """A restart at the stop deciding ``count`` boards with the player moved by the keys:
    [(cell, key, reason)], ended where no recorded board stood the player."""
    rows = []
    with tempfile.TemporaryDirectory() as scratch:
        deciding = restarted(Path(scratch))
        cell = start
        for step in range(count):
            raw = board_at(cell, STOP_TURN + GAME_TURNS_A_STEP * step)
            if raw is None:
                break
            _snapshot, key, reason = decide(deciding, raw)
            rows.append((cell, key, reason))
            cell = aim(cell, key) or cell
    return rows


class TheRecordingTest(unittest.TestCase):

    def test_the_stop_came_from_the_lure_and_the_sweep_on_two_pairs(self):
        tail = [row for row in CASE["recorded"] if row["turn"] >= 4004049]
        steps = {(tuple(row["position"]), row["key"], row["reason"]) for row in tail}
        self.assertIn(((14, 51), "6", quest_summon_answer.LURE_WALK_REASON), steps)
        self.assertIn(((14, 52), "4", quest_room_sweep.WALK_REASON), steps)
        self.assertIn(((15, 52), "9", quest_summon_answer.LURE_WALK_REASON), steps)
        self.assertIn(((14, 53), "1", quest_room_sweep.WALK_REASON), steps)
        self.assertEqual(CASE["recorded"][-1]["turn"], 4004106)
        # Nothing on any board of the stretch, at full HP.
        for raw in CASE["boards"]:
            self.assertEqual((raw["visible_monsters"], raw["detected_monsters"]), ([], []))
            self.assertEqual(raw["player"]["hp"], 890)
        # Every tracked summoner was dead: three each of the five races.
        races = [race for race, _turn in CASE["sweep_kills"]["kills"]]
        self.assertEqual(sorted(set(races)), [393, 441, 489, 581, 595])
        self.assertEqual({races.count(race) for race in set(races)}, {3})

    def test_the_members_lured_are_two_shadowers_off_the_board(self):
        snapshot, _key, _reason, deciding = decide_once(STOP_CELL)
        navigator = deciding._quest_navigators[QUEST]
        self.assertEqual({index: (race, cell) for index, (race, cell, _summons) in navigator.summon_group.items()},
                         {index: (SHAMBLER, cell) for index, cell in MEMBERS.items()})
        self.assertEqual(deciding._monrace_knowledge[SHADOWER].names[0], "あやしい影")
        self.assertFalse(snapshot.visible_monsters or snapshot.detected_monsters)
        # Their last cells are trees of the quest map: no cell in the light has a line into them.
        terrain = navigator.battlefield.terrain
        self.assertEqual({terrain[cell] for cell in MEMBERS.values()}, {"tree"})


class OneOwnerTest(unittest.TestCase):
    """For each cell of the two pairs, a restart at the stop decides the recorded board there."""

    @classmethod
    def setUpClass(cls):
        cls.decided = {}
        for pair in PAIRS:
            for cell in pair:
                snapshot, key, reason, deciding = decide_once(cell)
                cls.decided[cell] = (key, reason, deciding._quest_navigators[QUEST])

    def test_no_cell_of_a_pair_sends_the_player_back_to_the_other(self):
        for lure_cell, sweep_cell in PAIRS:
            there = aim(lure_cell, self.decided[lure_cell][0])
            back = aim(sweep_cell, self.decided[sweep_cell][0])
            self.assertFalse(there == sweep_cell and back == lure_cell, (lure_cell, sweep_cell, self.decided))

    def test_the_sweep_walks_on_toward_its_stop(self):
        for cell, (key, reason, navigator) in self.decided.items():
            self.assertEqual(reason, quest_room_sweep.WALK_REASON, (cell, key))
            self.assertEqual(navigator.sweep_stage, 11)
            target = aim(cell, key)
            self.assertLess(target[1], cell[1], (cell, key))   # west, toward [20,39] by the column 39

    def test_the_members_no_walk_looks_at_are_left_to_the_plan(self):
        for cell, (_key, _reason, navigator) in self.decided.items():
            self.assertIn(123, navigator.summon_unreached, cell)
            self.assertIsNone(navigator.summon_target, cell)

    def test_a_walk_from_the_stop_never_turns_back(self):
        rows = walk(12)
        cells = [cell for cell, _key, _reason in rows]
        self.assertGreaterEqual(len(rows), 3)
        self.assertEqual(len(cells), len(set(cells)), rows)
        self.assertEqual({reason for _cell, _key, reason in rows}, {quest_room_sweep.WALK_REASON})


class LookedForTest(unittest.TestCase):
    """DECLARED CONSTRUCTED: member 84 alone in the group, its last cell moved onto the open floor
    [15,76] (24 east of the stop cell, past the lit stretch [14..15,56..72], in the dark), set on the
    restart's first board; a board with no
    recorded one at the player's cell is the stop board with the player moved there.  The lure walks to
    a cell the last cell is looked at from, and the board there drops it from the group."""

    LAST = (15, 76)

    def test_the_lure_looks_for_it_and_it_leaves_the_group(self):
        rows = []
        original = quest_summon_answer.observe

        def observe(policy, snapshot, navigator, plan):
            if not rows and 84 in navigator.summon_group:
                race, _cell, summons = navigator.summon_group[84]
                navigator.summon_group = {84: (race, self.LAST, summons)}
                navigator.summon_target, navigator.summon_unreached = 84, {}
            return original(policy, snapshot, navigator, plan)

        with tempfile.TemporaryDirectory() as scratch, mock.patch.object(quest_summon_answer, "observe", observe):
            deciding = restarted(Path(scratch))
            cell = STOP_CELL
            for step in range(40):
                turn = STOP_TURN + GAME_TURNS_A_STEP * step
                raw = board_at(cell, turn)
                if raw is None:
                    raw = board_at(STOP_CELL, turn)
                    raw["player"]["y"], raw["player"]["x"] = cell
                _snapshot, key, reason = decide(deciding, raw)
                group = dict(deciding._quest_navigators[QUEST].summon_group)
                rows.append((cell, key, reason, group))
                if 84 not in group:
                    break
                cell = aim(cell, key) or cell
        self.assertEqual(rows[0][2], quest_summon_answer.LURE_WALK_REASON, rows)
        dropped = [row for row in rows if 84 not in row[3]]
        self.assertTrue(dropped, rows)
        self.assertLessEqual(quest_exposure.game_distance(dropped[0][0], self.LAST), 3, rows)


class RevertedTest(unittest.TestCase):
    """Before this change (``old_lure_cells``): the lure on [14,51] walks to [14,52] and the sweep on
    [14,52] walks back."""

    def test_the_old_cells_walk_back_and_forth(self):
        with mock.patch.object(quest_summon_answer, "lure_cells", old_lure_cells):
            decided = {cell: decide_once(cell)[1:3] for pair in PAIRS for cell in pair}
        self.assertEqual(decided[(14, 51)], ("6", quest_summon_answer.LURE_WALK_REASON))
        self.assertEqual(decided[(14, 52)], ("4", quest_room_sweep.WALK_REASON))
        # From [15,52] the lure steps to a shooting cell ([14,52] on a restart, [14,53] live at 4004104).
        self.assertEqual(decided[(15, 52)][1], quest_summon_answer.LURE_WALK_REASON)
        self.assertIn(aim((15, 52), decided[(15, 52)][0]), {(14, 52), (14, 53)})
        # From [14,53] (a shooting cell) the lure hands on and the sweep steps west ('1' live, '4' on a
        # restart: both to a cell the lure steps back from).
        self.assertEqual(decided[(14, 53)][1], quest_room_sweep.WALK_REASON)
        self.assertIn(aim((14, 53), decided[(14, 53)][0]), {(15, 52), (14, 52)})


def old_lure_cells(policy, snapshot, navigator, plan, board, index, *, close, wander=False):
    """``quest_summon_answer.lure_cells`` before n1-c life-231's change: a member that never comes is
    closed on to ``attack_cells`` of a monster built on its last cell, on the board or not, and the
    other cells by the split's sight line."""
    qsa = quest_summon_answer
    race, cell, summons = navigator.summon_group[index]
    froms = ([(cell[0] + dy, cell[1] + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)] if wander else [cell])
    open_cells = qsa._open_cells(navigator, snapshot)
    walkable = quest_plan_base._terrain_of(navigator, snapshot, water=False)
    refused = qsa.quest_alignment_split.refused_cells(policy, snapshot, navigator, plan)
    split = qsa.quest_alignment_split.split_of(plan)
    mark = None if split is None else qsa._side_of(policy, race, split)
    other_side = [] if mark is None else [
        (spot, vision) for side, spot, vision in qsa.quest_alignment_split.summoners(policy, snapshot, navigator, plan)
        if side != mark]
    others = [(entry[1], qsa._vision(policy, entry[0])) for other, entry in navigator.summon_group.items()
              if other != index]
    vision = qsa._vision(policy, race)
    reach = max(1, snapshot.light_radius or 1) if close else max(vision, qsa.MAX_PLAYER_SIGHT)
    occupied = {qsa._cell(position) for position in board.occupied}
    attack = None
    if close and qsa.never_comes(policy, snapshot, navigator, plan, board, index):
        member = next((monster for monster in qsa._on_board(snapshot) if monster.index == index), None)
        if member is None:
            knowledge = policy._monrace_knowledge.get(race)
            hp = int(getattr(knowledge, "max_hp", 0) or 0)
            names = getattr(knowledge, "names", None) or ("",)
            member = MonsterState(index=index, position=Position(*cell), hp=hp, max_hp=hp, distance=0,
                                  friendly=False, pet=False, name=names[0], race_id=race, can_summon=bool(summons))
        attack = {qsa._cell(spot) for spot in qsa.attack_cells(policy, snapshot, navigator, member)}
    by_count = {}
    for spot, kind in walkable.items():
        if (kind not in qsa._STAND or spot in refused or spot in occupied
                or (attack is None and min(quest_exposure.game_distance(spot, at) for at in froms) > reach)):
            continue
        if attack is not None:
            pulls = spot in attack
        else:
            pulls = any(qsa._sight_line(open_cells, spot, at) if close else qsa._acts(open_cells, at, vision, spot)
                        for at in froms)
        if not pulls or any(qsa._acts(open_cells, where, seen, spot) for where, seen in other_side):
            continue
        count = sum(1 for where, seen in others if qsa._acts(open_cells, where, seen, spot))
        by_count.setdefault(count, set()).add(spot)
    return by_count


def revert():
    """Before this change, for the no-alternation property (tests/test_quest_no_alternation_property.py)."""
    return (mock.patch.object(quest_summon_answer, "lure_cells", old_lure_cells),)


if __name__ == "__main__":
    unittest.main()
