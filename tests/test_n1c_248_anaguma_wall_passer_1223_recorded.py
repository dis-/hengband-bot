"""n1-c life-248: a wall-passer read on the floor vetoes the Anaguma pocket for the floor visit
(anaguma ``_wall_passer_on_floor``, 2026-12-23).

Recorded (tests/extract_n1c_248_anaguma_wall_passer_1223_fixture.py,
``n1c-248-anaguma-wall-passer-1223``): n1-c life-248 (Zombie Magic-Eater Lv33, HP 607/607,
telepathy), Angband 44F, 2026-12-23 16:44 on bot-6d9667e47, stopped by the loop guard
(``confined to [(31, 26), (31, 28), (31, 30), (32, 27), (32, 29), (32, 31)] over 40 decisions``).
The Anaguma plan for the blue octaroks (race 1411, FRIENDS, one awake) dug a zigzag west from
(32,32) to (31,26).  From (31,26) the telepathy reached a sleeping Dreadmaster (race 690,
PASS_WALL) at (11,25), 20 cells off; one cell east it did not.  Each arrival at (31,26) released
the plan for the wall-passer (``anaguma:walk`` 7/1 west, then ``explore`` 3/9 east); the
reading's 50-game-turn latch (``_latched``, n1-b life-367's fix of 2026-11-11) ran out during the
five steps back east (about 10 game turns a step), and a new plan for the octaroks with its start
at (31,26) walked the player back (22 ``anaguma:walk`` rows) until the loop guard stopped the bot.

The fix: a wall-passer read on the floor (in view or detection) holds the pocket's veto for the
rest of the floor visit (the monster does not leave the floor when the board stops showing it;
floor_visit_memory forgets the reading on a floor change).  The exploration then owns the walk.

DECLARED CONSTRUCTED (as tests/test_n1b_463_remembered_t1_wait_1220_recorded.py):
* the absorbed-power lists (``_me_device_lists``), the staff absorption record and the absorbed
  powers' landed uses of the floor (``_me_power_floor``) are the capture's policy-state.json
  (16:44:00); the boards carry none;
* each board after a posted key carries ``_completed_operation_owner`` (the executor's completion
  of the previous decision), named with the replayed reason when the replayed key is the live one;
* the skill experience is primed as tests/support/recorded.skill does.
The recorded boards are otherwise replayed unchanged, each decision posting the live key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path

from hengbot import anaguma, me_powers, me_staff_sequence
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-248-anaguma-wall-passer-1223" / "boards.json.xz"
DREADMASTER = 690
OCTAROK = 1411
START = Position(31, 26)          # the re-made plans' start: the only cell the telepathy reached (11,25)
EAST = Position(32, 27)
CONFINED = {(31, 26), (31, 28), (31, 30), (32, 27), (32, 29), (32, 31)}
FIRST_PLAN = 109451               # live ``anaguma:walk`` '4' at (32,33): the first plan of the capture


class AnagumaWallPasser248Test(unittest.TestCase):
    payload = None
    rows = None

    @classmethod
    def setUpClass(cls):
        if cls.payload is None:
            cls.payload = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
        cls.races = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.dungeons = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
        if cls.rows is None:
            cls.rows = cls._replay()

    @classmethod
    def _floor_memory(cls, floor_key, first_turn):
        uses = [me_powers.Use(served=tuple(use["served"]), used=tuple(use["used"]), trigger=use["trigger"],
                              position=Position(y=use["position"][0], x=use["position"][1]),
                              turn=use["turn"], reason=use["reason"], key=use["key"])
                for use in cls.payload["me_power_floor"]["uses"] if use["turn"] < first_turn]
        return me_powers.FloorMemory(floor=floor_key, turn=first_turn, uses=uses)

    @classmethod
    def _replay(cls):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor's completion of the previous decision (_completed_operation_owner) added to each board
        """Every recorded board in order, one fresh policy, the live key posted after each decision.
        One row per board: (live row, replayed key, replayed reason, player cell)."""
        boards = [copy.deepcopy(raw) for raw in cls.payload["boards"]]
        decisions = cls.payload["decisions"]
        policy = HengbotPolicy(monrace_knowledge=dict(cls.races), dungeon_knowledge=dict(cls.dungeons))
        first = parse_snapshot(copy.deepcopy(boards[0]), cls.races)
        policy.prime(first)
        me_staff_sequence.state(policy).absorbed = dict(cls.payload["absorbed"])
        setattr(policy, me_powers.MEMORY, cls._floor_memory(first.floor_key, first.turn))
        rows, previous = [], None
        for count, (raw, live) in enumerate(zip(boards, decisions)):
            assert live["turn"] == raw["turn"], (live["turn"], raw["turn"])
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            skill(policy, raw)
            snapshot = parse_snapshot(raw, cls.races)
            policy._me_device_lists = {kind: (snapshot.turn, tuple(lines))
                                       for kind, (_turn, lines) in cls.payload["me_device_lists"].items()}
            with contextlib.redirect_stdout(io.StringIO()):
                key = str(policy.choose_key(snapshot))
            rows.append((live, key, policy.last_reason, snapshot.player.position))
            previous = None
            if live["key"]:
                previous = policy.last_reason if key == live["key"] else live["reason"]
                policy.confirm_key_posted(live["key"])
        return rows

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.races)

    # the record -----------------------------------------------------------------------------
    def test_the_record(self):
        live = self.payload["decisions"]
        walks = [row for row in live if row["reason"] == anaguma.REASON_WALK
                 and row["decision_sequence"] > FIRST_PLAN]
        self.assertGreaterEqual(len(walks), 20)
        self.assertTrue(all(row["key"] in ("1", "7") for row in walks))
        self.assertIn("PASS_WALL", self.races[DREADMASTER].flags)
        self.assertIn("FRIENDS", self.races[OCTAROK].flags)
        at_start = at_east = 0
        for raw in self.payload["boards"]:
            board = self.board(raw)
            shown = [m for m in board.detected_monsters if m.race_id == DREADMASTER]
            if board.player.position == START:
                at_start += 1
                self.assertEqual([(m.position, m.asleep) for m in shown], [(Position(11, 25), True)], raw["turn"])
            elif board.player.position == EAST:
                at_east += 1
                self.assertEqual(shown, [], raw["turn"])
        self.assertGreaterEqual((at_start, at_east), (5, 5))

    # the fix --------------------------------------------------------------------------------
    def test_no_pocket_once_a_wall_passer_was_read_on_the_floor(self):
        """A wall-passer is read on the first board already (the veto is ``wall-passer``); from
        then on no plan is made on the floor, so no board walks back west to (31,26).
        Unfixed: the latch runs out and ``anaguma:walk`` answers the live walk boards."""
        anaguma_rows = [(row[0]["decision_sequence"], row[2], row[1]) for row in self.rows
                        if row[2] and row[2].startswith(("anaguma:", anaguma.REASON_MELEE))]
        self.assertEqual(anaguma_rows, [])

    def test_where_the_bot_goes_instead(self):
        """On the boards where the live bot walked back west for a new plan, the exploration (or
        the fight in front of it) answers: no west step toward the start (31,26) from the
        confined cells.  The first plan's board (32,33) is answered by the exploration too."""
        replaced = [row for row in self.rows if row[0]["reason"] == anaguma.REASON_WALK]
        self.assertGreaterEqual(len(replaced), 20)
        for live, key, reason, cell in replaced:
            with self.subTest(sequence=live["decision_sequence"], key=key, reason=reason):
                self.assertFalse(reason.startswith("anaguma:"))
                if (cell.y, cell.x) in CONFINED:
                    self.assertNotIn(key, ("1", "7", "4"))

    def test_the_boards_before_the_first_plan_keep_the_live_keys(self):
        """Before the first plan the veto already held (``wall-passer``/``runners``), so the fix
        changes nothing there: the replay gives the live keys, but for the two absorbed-power
        rows (109439, 109442) whose ``UBs`` the replay reads as ``UCw`` without the fix too."""
        before = [row for row in self.rows if row[0]["decision_sequence"] < FIRST_PLAN]
        self.assertEqual(len(before), 30)
        differ = [row[0]["decision_sequence"] for row in before if row[1] != row[0]["key"]]
        self.assertEqual(differ, [109439, 109442])


if __name__ == "__main__":
    unittest.main()
