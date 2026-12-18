"""No staircase while Word of Recall counts down on a dungeon floor (recall_stairs, recall-stair-guard-1218).

The game's own bug (reproduced on the real binary): a stair to a saved floor taken on the game turn
the Recall fires lands on dungeon id 0 (「荒野 N階」), and every later save fails to load
(dungeon-record.cpp:44).  n1-e life-019 2026-12-18 12:53:12 (Mountain 39F, ``return:wait-recall``
pending) took ``flee:stairs`` '<' and the next board was dungeon 0 level 38; at 14:06 the town
picked dungeon 0 as its alternate ('rha').  The server's records are not readable here, so the
boards are other recorded lives' boards, and each test states what was constructed.

* Stairs (n1-c life-242, tests/test_n1c_242_climb_leads_back_1218_recorded.py, the same open-loop
  replay): 71F's first board answers with the up stair underfoot ('<'), 70F's flight board with
  the quiet way back down ('>', ``emergency:stairs``).  DECLARED CONSTRUCTED: ``recalling`` set on
  that board only (the life read no Recall there).
* The lethal exception (the same 70F flight board, ``cornered``): DECLARED CONSTRUCTED the HP 150
  under the next action's p95 damage (153), the Teleportation scrolls taken out and the absorbed
  *Destruction* (staff 29) left out, so 3.1 即死 holds with no same-turn escape means.  No recorded
  board of a recalling life with that verdict was available here.
* Dungeon 0 (n1-a life-550, tests/test_town_end_dive_stockout_1218_recorded.py): the town board
  whose town end dives to the deepest enterable dungeon (19).  DECLARED CONSTRUCTED: dungeon 0
  added to the entered list with a recall landing between 19's and the refused 90F.
* The event (n1-c life-242's 71F board): DECLARED CONSTRUCTED the floor as dungeon 0 at level 38.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path

from hengbot import (
    ladder_descent, life_records, me_capability, me_staff_sequence, overextend_ceiling, recall_stairs,
    town_end_dive, wilderness_floor_event)
from hengbot.dungeon_knowledge import WILDERNESS_DUNGEON_ID
from hengbot.model import TVAL_SCROLL, parse_snapshot
from hengbot.policy_constants import WAIT_KEY
from tests import test_n1c_242_climb_leads_back_1218_recorded as climb
from tests import test_town_end_dive_stockout_1218_recorded as stockout
from tests.support.recorded import skill

STAIR_KEYS = ("<", ">")
CORNERED_HP = 150
DESTRUCTION_STAFF = "staff:29"
DESTRUCTION_NAME = me_capability.names("staff", 29)[0]


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: recalling, and for ``cornered`` the HP and the same-turn means, on the last board (module docstring)
def replay(last_turn, *, recalling, cornered=False):
    """(policy, board, key, reason) of the open-loop replay's board ``last_turn``.  ``cornered``:
    that board's HP under its next action's p95 damage (153), no Teleportation scroll in the pack
    and no absorbed *Destruction* (staff 29): 3.1 即死 with no same-turn escape means."""
    directory = tempfile.TemporaryDirectory()
    climb.DIRECTORIES.append(directory)
    policy = climb._policy(Path(directory.name), climb.MONRACE)
    me_staff_sequence.state(policy).absorbed = dict(climb.CASE["absorbed"])
    setattr(policy, overextend_ceiling.CEILING, climb.CASE["overextend_ceiling"])
    for raw in climb.CASE["boards"]:
        raw = copy.deepcopy(raw)
        skill(policy, raw)
        policy._me_device_lists = climb.device_lists(raw["turn"])
        if raw["turn"] == last_turn and recalling:
            raw["player"]["recalling"] = True
        if raw["turn"] == last_turn and cornered:
            raw["player"]["hp"] = CORNERED_HP
            raw["inventory"] = [item for item in raw["inventory"]
                                if not (item["tval"] == TVAL_SCROLL and item["sval"] in (8, 9))]
            absorbed = {name: count for name, count in climb.CASE["absorbed"].items()
                        if name != DESTRUCTION_STAFF}
            me_staff_sequence.state(policy).absorbed = absorbed
            policy._me_device_lists = {
                kind: (turn, tuple(row for row in rows if row["name"] != DESTRUCTION_NAME))
                for kind, (turn, rows) in policy._me_device_lists.items()}
        board = parse_snapshot(raw, climb.MONRACE)
        with redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if raw["turn"] == last_turn:
            return policy, board, key, policy.last_reason
        if key:
            policy.confirm_key_posted(key)
    raise AssertionError(last_turn)


class StairsWhileRecallingTest(unittest.TestCase):
    def test_the_up_stair_is_taken_when_not_recalling(self):
        _policy, board, key, _reason = replay(climb.FIRST_71F_TURN, recalling=False)
        self.assertEqual((board.dungeon_level, board.player.position), (71, climb.STAIR_71F))
        self.assertEqual(key, "<")

    def test_the_up_stair_is_refused_while_recalling(self):
        policy, board, key, reason = replay(climb.FIRST_71F_TURN, recalling=True)
        self.assertTrue(board.player.recalling)
        self.assertFalse(recall_stairs.lethal(policy, board))
        self.assertFalse(policy._is_upstairs_target(board, board.grid_at(climb.STAIR_71F)))
        self.assertIsNone(ladder_descent.climb_key(policy, board, board.grid_at(climb.STAIR_71F)))
        self.assertNotIn(key[:1], STAIR_KEYS, reason)

    def test_the_down_stair_is_taken_when_not_recalling(self):
        _policy, board, key, reason = replay(climb.FLIGHT_TURN, recalling=False)
        self.assertEqual((board.dungeon_level, board.player.position), (70, climb.STAIR_70F))
        self.assertEqual((key, reason), (">", "emergency:stairs"))

    def test_the_down_stair_is_refused_while_recalling(self):
        policy, board, key, reason = replay(climb.FLIGHT_TURN, recalling=True)
        self.assertFalse(recall_stairs.lethal(policy, board))
        self.assertIsNone(policy._escape_by_stairs(board))
        self.assertFalse(policy._is_descent_target(board, board.grid_at(climb.STAIR_70F)))
        self.assertEqual(policy._usable_downstairs(board), set())
        self.assertNotIn(key[:1], STAIR_KEYS, reason)

    def test_the_envelope_turns_a_stair_key_into_the_recall_wait(self):
        """A producer that posts '<' without the stair answers (recall_stairs ``guard``)."""
        policy, board, _key, _reason = replay(climb.FIRST_71F_TURN, recalling=True)
        with redirect_stdout(io.StringIO()):
            key = recall_stairs.guard(policy, board, "<")
        self.assertNotIn(key[:1], STAIR_KEYS)
        self.assertEqual(policy.last_reason, recall_stairs.WAIT_REASON)
        policy, board, _key, _reason = replay(climb.FIRST_71F_TURN, recalling=False)
        self.assertEqual(recall_stairs.guard(policy, board, "<"), "<")


class LethalExceptionTest(unittest.TestCase):
    def test_the_only_escape_from_death_takes_the_stair_while_recalling(self):
        """70F's flight board, cornered: the stair is the only escape from death this turn."""
        policy, board, key, reason = replay(climb.FLIGHT_TURN, recalling=True, cornered=True)
        self.assertTrue(board.player.recalling)
        self.assertTrue(recall_stairs.lethal(policy, board))
        self.assertFalse(recall_stairs.refuses(policy, board))
        self.assertEqual((key, reason), (">", "emergency:stairs"))

    def test_without_the_recall_the_cornered_board_takes_the_same_stair(self):
        _policy, _board, key, reason = replay(climb.FLIGHT_TURN, recalling=False, cornered=True)
        self.assertEqual((key, reason), (">", "emergency:stairs"))


class WildernessNeverADestinationTest(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.policy = climb._policy(Path(holder.name), dict(stockout.MONRACE))
        with redirect_stdout(io.StringIO()):
            self.policy.prime(parse_snapshot(copy.deepcopy(stockout.STOP), stockout.MONRACE))
        self.policy._target_dungeon_id = stockout.ANGBAND
        plain = parse_snapshot(copy.deepcopy(stockout.STOP), stockout.MONRACE)
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: dungeon 0 listed with a landing between 19's and 90F (module docstring)
        self.board = replace(
            plain, entered_dungeon_ids=(WILDERNESS_DUNGEON_ID, *plain.entered_dungeon_ids),
            dungeon_recall_depths={**plain.dungeon_recall_depths, WILDERNESS_DUNGEON_ID: 88})

    def test_a_held_dungeon_0_is_not_the_recall_destination(self):
        """n1-e life-019 14:06 held dungeon 0 as its target and recalled with 'rha'.  DECLARED
        CONSTRUCTED: the target set to dungeon 0.  The town's recall destination drops it for a
        safe alternate, and the town end's dive below the refused Angband never picks it."""
        self.policy._target_dungeon_id = WILDERNESS_DUNGEON_ID
        with redirect_stdout(io.StringIO()):
            _destination, dungeon_id = self.policy._town_recall_destination(
                self.board, safety_gate=False)
        self.assertNotEqual(dungeon_id, WILDERNESS_DUNGEON_ID)
        self.policy._target_dungeon_id = stockout.ANGBAND
        with redirect_stdout(io.StringIO()):
            answer = town_end_dive.town_end_key(self.policy, self.board, stockout.LIVE_LEAVES,
                                                ("recall_departure_ready",))
        self.assertEqual(answer, WAIT_KEY)
        self.assertEqual(self.policy._target_dungeon_id, stockout.DEEPEST_ENTERABLE)

    def test_the_alternate_pick_and_the_recall_letter_never_name_dungeon_0(self):
        self.assertFalse(self.policy._destination_allowed(self.board, WILDERNESS_DUNGEON_ID))
        pick = self.policy._pick_alternate_dungeon(
            self.board, max_entry_depth=89, prefer_deepest=True, refused_dungeon=stockout.ANGBAND,
            depth_floor=False)
        self.assertNotEqual(pick, WILDERNESS_DUNGEON_ID)
        self.assertIsNone(self.policy._recall_selection_key(self.board, WILDERNESS_DUNGEON_ID))
        letter = self.policy._recall_selection_key(self.board, stockout.DEEPEST_ENTERABLE)
        self.assertEqual(letter, chr(ord("a") + self.board.entered_dungeon_ids.index(
            stockout.DEEPEST_ENTERABLE)))


class CorruptFloorEventTest(unittest.TestCase):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the 71F board's floor as dungeon 0 level 38 (module docstring)
    def test_one_event_per_life(self):
        raw = copy.deepcopy(next(raw for raw in climb.CASE["boards"]
                                 if raw["turn"] == climb.FIRST_71F_TURN))
        ordinary = parse_snapshot(copy.deepcopy(raw), climb.MONRACE)
        raw["floor"]["dungeon_id"] = WILDERNESS_DUNGEON_ID
        raw["floor"]["level"] = 38
        corrupt = parse_snapshot(raw, climb.MONRACE)
        self.assertEqual(corrupt.floor_key, (0, 38, 0))
        with tempfile.TemporaryDirectory() as directory:
            slot = Path(directory) / "n1-e"
            jsonlog = slot / "life-019" / "jsonlog"
            jsonlog.mkdir(parents=True)
            policy = climb._policy(Path(directory), climb.MONRACE)
            setattr(policy, life_records.PATH, jsonlog / life_records.SUMMARY_FILE)
            with redirect_stdout(io.StringIO()):
                self.assertFalse(wilderness_floor_event.observe(policy, ordinary))
                self.assertTrue(wilderness_floor_event.observe(policy, corrupt))
                self.assertFalse(wilderness_floor_event.observe(policy, corrupt))
            lines = (slot / "events.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            event = json.loads(lines[0])
            self.assertEqual(
                (event["event"], event["instance"], event["life"], event["dungeon"], event["depth"],
                 event["turn"]),
                ("save-corrupt-wilderness-floor", "n1-e", 19, 0, 38, corrupt.turn))


if __name__ == "__main__":
    unittest.main()
