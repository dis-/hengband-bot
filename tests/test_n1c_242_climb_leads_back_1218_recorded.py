"""n1-c life-242 (Magic-Eater Lv40), Angband 71F <-> 70F, 2026-12-18 01:27:06-01:27:47: the loop.

The life's over-extension ceiling was 69 (angband_cap ``cap``), so 71F and 70F both lay past it
and the climb owned the floor (dive_floor ``climbing``).  On 71F at (22,63), nothing in view, the
climb (ladder_descent ``climb_key``) took the up stair underfoot (``angband-cap-95:ascend``).  It
landed on 70F's down stair at (38,56), 17 cells from a sleeping Greater Balrog with a sleeping
Maulotaur, and the emergency ladder's stair escape took that stair back to the 71F it had left
quietly (fled_floor_stairs ``quiet_way_back``, ``emergency:stairs``), noting the flight.  Back on
71F the up stair was recorded as one back to a fled floor (``leads_back``), but the climb read
the grid-only answer, which did not ask, and took it again: 39 round trips until the loop
detector stopped the bot.  The climb now reads the answer that refuses it (policy ``_is_upstairs_target``).

The fixture (tests/extract_n1c_242_climb_leads_back_1218_fixture.py): the capture's player-turn
boards, the live decisions, the absorption record and the over-extension ceiling the decisions
report (bot-decisions.jsonl ``over_extension.angband_overextend_ceiling``: the policy-state
capture does not carry ``_overextend_ceiling``).

DECLARED REPLAY (open loop): a fresh policy (tests.support.recorded ``_policy``) with the capture's
absorption record and the recorded ceiling is given the recorded boards in order through
``choose_key``; its keys are not sent and no use it sends is answered, so the fresh policy asks
for the same new-floor detection on every 71F board until the board where the live bot had none
left to cast (turn ``CLIMB_TURN``, after the live ``detect-all:powerful``).  Its first 71F board
answers the sensed monsters with the stair escape (the live bot cast detections there), so the
ordinary climb is shown by ``climb_key`` itself on that board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path

from hengbot import (
    fled_floor_stairs, ladder_descent, me_capability, me_staff_sequence, overextend_ceiling)
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-242-climb-leads-back-1218" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STAIR_71F = Position(22, 63)
STAIR_70F = Position(38, 56)
FIRST_71F_TURN = 2886637   # the first 71F board of the capture
FLIGHT_TURN = 2886649      # 70F: the first way back down the replay takes
CLIMB_TURN = 2886740       # 71F: the live ``angband-cap-95:ascend`` after ``detect-all:powerful``
DIRECTORIES = []


def device_lists(turn):
    """DECLARED CONSTRUCTED: the Magic-Eater's device lists from the capture's absorption record
    (the counts as charges, 95% success; the capture carries no list, and a fresh process would
    first read them, me_powers_refresh ``list_pending``).  *Destruction* is staff 29 (5 absorbed),
    which the live decisions read as held (depth_safety ``missing`` [] at 71F)."""
    rows = {}
    for name, count in CASE["absorbed"].items():
        kind, sval = name.split(":")
        rows.setdefault(kind, []).append({
            "name": me_capability.names(kind, int(sval))[0], "current": count, "max": count,
            "charging": 0, "fail": 5, "success": 95})
    return {kind: (turn, tuple(found)) for kind, found in rows.items()}


def replay(last_turn):
    """(policy, [(board, key, reason)]) of the open-loop replay through the first board of
    ``last_turn``."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    me_staff_sequence.state(policy).absorbed = dict(CASE["absorbed"])
    setattr(policy, overextend_ceiling.CEILING, CASE["overextend_ceiling"])
    rows = []
    for raw in CASE["boards"]:
        skill(policy, raw)
        policy._me_device_lists = device_lists(raw["turn"])
        board = parse_snapshot(copy.deepcopy(raw), MONRACE)
        key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
        rows.append((board, key, policy.last_reason))
        if raw["turn"] == last_turn:
            break
    return policy, rows


class RecordTest(unittest.TestCase):
    def test_the_record(self):
        """The live loop: the climb up from 71F, the stair escape down from 70F."""
        live = [(row["level"], row["reason"], row["key"]) for row in CASE["decisions"]]
        ascents = live.count((71, "angband-cap-95:ascend", "<"))
        escapes = live.count((70, "emergency:stairs", ">"))
        self.assertGreaterEqual(min(ascents, escapes), 30)
        self.assertEqual(live[-1][1], "loop-detected")
        self.assertEqual(CASE["overextend_ceiling"], 69)
        boards = [parse_snapshot(copy.deepcopy(raw), MONRACE) for raw in CASE["boards"]]
        top = next(board for board in boards if board.dungeon_level == 71)
        self.assertEqual(top.player.position, STAIR_71F)
        self.assertTrue(top.grid_at(STAIR_71F).has_up_stairs)
        below = next(board for board in boards if board.dungeon_level == 70)
        self.assertEqual(below.player.position, STAIR_70F)
        self.assertTrue(below.grid_at(STAIR_70F).has_down_stairs)
        self.assertTrue(all(m.asleep for m in below.visible_monsters if m.hostile))


class ClimbLeadsBackTest(unittest.TestCase):
    def test_an_ordinary_climb_takes_the_stair_underfoot(self):
        """No flight noted: the climb takes 71F's up stair underfoot."""
        policy, rows = replay(FIRST_71F_TURN)
        board = rows[-1][0]
        self.assertEqual((board.dungeon_level, board.player.position), (71, STAIR_71F))
        self.assertFalse(fled_floor_stairs.leads_back(policy, board, STAIR_71F))
        key = ladder_descent.climb_key(policy, board, board.grid_at(STAIR_71F))
        self.assertEqual((key, policy.last_reason), ("<", "angband-cap-95:ascend"))

    def test_the_way_back_down_is_the_quiet_one(self):
        """70F: the stair escape takes the quiet way back to 71F and notes the flight."""
        policy, rows = replay(FLIGHT_TURN)
        board, key, reason = rows[-1]
        self.assertEqual((board.dungeon_level, board.player.position), (70, STAIR_70F))
        self.assertEqual((key, reason), (">", "emergency:stairs"))

    def test_the_climb_does_not_take_the_stair_back_to_the_fled_floor(self):
        """71F after the flight: the stair underfoot leads back to the fled 70F; the climb does
        not take it, and the floor is explored for another up stair (no wait, no descent)."""
        policy, rows = replay(CLIMB_TURN)
        board, key, reason = rows[-1]
        self.assertEqual((board.dungeon_level, board.player.position), (71, STAIR_71F))
        self.assertTrue(fled_floor_stairs.leads_back(policy, board, STAIR_71F))
        self.assertFalse(policy._is_upstairs_target(board, board.grid_at(STAIR_71F)))
        self.assertEqual(reason, "explore")
        self.assertNotIn(key, ("<", ">", ""))
        self.assertIsNone(ladder_descent.climb_key(policy, board, board.grid_at(STAIR_71F)))


if __name__ == "__main__":
    unittest.main()
