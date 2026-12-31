"""n1-c life-259: the approach to *Destruction* goes on to its cast; the rest's step-out does not walk
it back from the cell it reached (supervisor 2026-12-31, threat_tiers ``approach_unseen``).

Recorded (tests/extract_n1c_259_t1_step_approach_loop_1231_fixture.py): n1-c life-259 (Zombie
Magic-Eater Lv37, no telepathy), Angband 46F, 2026-12-31 17:38 on bot-ed6fda79a, ``loop-detected``.
The rest's Detect Evil (4440180) showed two 手のドルジ (race 748, NEVER_MOVE, awake) at (14,7) and
(14,9); the approach walked to (23,23), 17 from the second, inside the powered *Destruction*'s
sure 18.  The powered cast (4440220) failed, the approach was already forgotten, and
``remembered-t1:step-out`` walked down the diagonal until a rest's Detect Evil started the approach
again: (23,23)-(26,26), -(27,27), -(27,28), every later arrival at (23,23) without a detection.

DECLARED CONSTRUCTED:
* the replay starts at 4440191 with the floor's landed uses before it (``_me_power_floor``), the
  absorbed-power lists and the absorption record of the capture's policy-state.json; the boards
  carry none.  Each board after a posted key carries ``_completed_operation_owner`` as
  tests/test_n1b_463_remembered_t1_wait_1220_recorded.py does; the live key is posted after every
  decision, so the player follows the live walk whatever was answered;
* the last three tests add one board after the detection of 4440229: the recorded detection board
  4440220 (its target shown) or 4440229 itself (nothing shown), 10 game turns later; and the count
  of failed casts at its bound.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path

from hengbot import destruction_use, me_powers, me_staff_sequence, remembered_t1_wait, threat_tiers
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.model import BOARD_SNAPSHOT_TYPES, Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-259-t1-step-approach-loop-1231" / "boards.json.xz"
FIRST = 4440191     # the rest's detection: the approach starts at (25,25)
SHOWN = 4440220     # the detection at (23,23): live 'UA3'
FAILED = 4440229    # 「呪文をうまく唱えられなかった！」 at (23,23): live step-out
ARRIVALS = (4440310, 4440403, 4440511)  # the later arrivals at (23,23): live step-out
HALT = 4440519
USE_CELL = Position(23, 23)
HAND_DRUJ, DRUJ_CELL = 748, Position(14, 9)
DETECT = ("mAp", "me-power:approach-target-unseen:detect-evil")
CAST = ("UA3", "emergency:destruction:powered")


class T1StepApproachLoop259Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
        cls.races = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.dungeons = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
        cls.live = {}
        for row in cls.payload["decisions"]:
            cls.live.setdefault(row["turn"], row)
        cls.boards = {raw["turn"]: raw for raw in cls.payload["snapshots"]
                      if raw["type"] in BOARD_SNAPSHOT_TYPES and raw["turn"] >= FIRST}

    def start(self):
        policy = HengbotPolicy(monrace_knowledge=dict(self.races), dungeon_knowledge=dict(self.dungeons))
        first = parse_snapshot(copy.deepcopy(self.boards[FIRST]), self.races)
        policy.prime(first)
        me_staff_sequence.state(policy).absorbed = dict(self.payload["absorbed"])
        uses = [me_powers.Use(served=tuple(use["served"]), used=tuple(use["used"]), trigger=use["trigger"],
                              position=Position(*use["position"]), turn=use["turn"], reason=use["reason"],
                              key=use["key"])
                for use in self.payload["me_power_floor"]["uses"] if use["turn"] < FIRST]
        setattr(policy, me_powers.MEMORY,
                me_powers.FloorMemory(floor=first.floor_key, turn=FIRST, uses=uses))
        return policy

    def ask(self, policy, raw, completed):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor's completion of the previous decision (_completed_operation_owner) added to each board
        raw = copy.deepcopy(raw)
        if completed:
            raw["_completed_operation_sequence"] = raw["turn"]
            raw["_completed_operation_owner"] = completed
        skill(policy, raw)
        snapshot = parse_snapshot(raw, self.races)
        policy._me_device_lists = {kind: (snapshot.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.payload["me_device_lists"].items()}
        with contextlib.redirect_stdout(io.StringIO()):
            key = str(policy.choose_key(snapshot))
        return key, policy.last_reason

    def replay(self, until):
        """{turn: (key, reason)} of the recorded boards up to ``until``, the policy, and the
        reason the last posted key completes."""
        policy, answers, completed = self.start(), {}, None
        for turn, raw in self.boards.items():
            if turn > until:
                break
            answers[turn] = self.ask(policy, raw, completed)
            live = self.live[turn]
            if turn == until:
                break
            completed = answers[turn][1] if answers[turn][0] == live["key"] else live["reason"]
            policy.confirm_key_posted(live["key"])
        return policy, answers

    # the record -----------------------------------------------------------------------------
    def test_the_record(self):
        shown = [monster for monster in self.boards[SHOWN]["detected_monsters"] if monster["race_id"] == HAND_DRUJ]
        self.assertIn((DRUJ_CELL.y, DRUJ_CELL.x, False), [(m["y"], m["x"], m["asleep"]) for m in shown])
        self.assertEqual(game_distance(USE_CELL, DRUJ_CELL), 17)
        self.assertLessEqual(17, destruction_use.POWERED_RADIUS)
        self.assertEqual((self.live[SHOWN]["key"], self.live[SHOWN]["reason"]), CAST)
        for turn in (FAILED, *ARRIVALS):
            self.assertEqual(self.live[turn]["reason"], remembered_t1_wait.STEP_REASON)
            board = parse_snapshot(copy.deepcopy(self.boards[turn]), self.races)
            self.assertEqual(board.player.position, USE_CELL)
            self.assertFalse([m for m in board.detected_monsters if m.race_id == HAND_DRUJ])
        self.assertIn("NEVER_MOVE", self.races[HAND_DRUJ].flags)

    # the fix -----------------------------------------------------------------------------------
    def test_the_approach_goes_on_to_its_cast(self):
        """Unfixed: ``remembered-t1:step-out`` on 4440229 and on every later arrival."""
        _policy, answers = self.replay(HALT)
        self.assertEqual(answers[SHOWN], CAST)
        for turn in (FAILED, *ARRIVALS):
            self.assertEqual(answers[turn], DETECT, turn)
        self.assertFalse([turn for turn, (_key, reason) in answers.items()
                          if reason == remembered_t1_wait.STEP_REASON])
        # Off the use's cell the one answer is the approach's step.
        self.assertEqual({reason for turn, (_key, reason) in answers.items()
                          if turn not in (4440214, SHOWN, FAILED, *ARRIVALS)},
                         {threat_tiers.APPROACH_REASON})

    def after_the_detection(self, board):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: one board added after 4440229's detection, a recorded board 10 game turns later
        policy, answers = self.replay(FAILED)
        self.assertEqual(answers[FAILED], DETECT)
        policy.confirm_key_posted(DETECT[0])
        raw = copy.deepcopy(self.boards[board])
        raw["turn"] = FAILED + 10
        raw["messages"] = copy.deepcopy(self.boards[SHOWN]["messages"])
        return policy, self.ask(policy, raw, DETECT[1])

    def test_the_failed_cast_is_made_again_once_shown(self):
        _policy, answer = self.after_the_detection(SHOWN)
        self.assertEqual(answer, CAST)

    def test_a_target_not_shown_by_the_detection_ends_the_approach(self):
        policy, answer = self.after_the_detection(FAILED)
        self.assertEqual(answer[1], remembered_t1_wait.STEP_REASON)
        self.assertIsNone(getattr(policy, threat_tiers.APPROACH_MEMORY))

    def test_the_retry_bound_ends_the_approach(self):
        # Constructed: the failed casts in a row counted one below the bound before 4440229.
        policy, _answers = self.replay(SHOWN)
        policy.confirm_key_posted(CAST[0])
        memory = getattr(policy, destruction_use.MEMORY)
        memory.failed_casts = (memory.pending[0], me_powers.FAILURES_PER_PLACE - 1)
        answer = self.ask(policy, self.boards[FAILED], CAST[1])
        self.assertEqual(answer[1], remembered_t1_wait.STEP_REASON)


if __name__ == "__main__":
    unittest.main()
