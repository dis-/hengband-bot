"""The step off damaging ground onto a safe cell passes the low-HP walk gate, and a loss that
goes on is never rested or waited through to death (ongoing_damage).

n1-b life-429 (Klackon Magic-Eater Lv42, max HP 694, build bot-a853b568c) died on Angband 89F
(2026-12-05 22:09:54, turn 9714845) standing on the deep lava pool (12,12) (terrain 85, fire
resisted: 23-31 a game tick, hp-mp-processor.cpp via world-turn-processor.cpp:72-92).  At HP 393
(below the walk gate's line max(694 / 2, 694 - 300) = 394) every board's answer was the step off
the lava (damaging_ground ``step_off_key``, owner 2026-11-04 「先に出る」), and the low-HP walk
gate (policy ``_low_hp_walk_gate``, USER DECISION 2026-10-03) replaced it, because the step off
was not one of its checked steps.  On 9714704 every cell around was lava (the step a crossing)
and the gate's answer was the absorbed *Destruction* (the lava's loss read as a threat); it turned
the cells around into floor and walls and left the player's own cell lava.  From 9714707 the step
'9' went onto that floor, and the gate put Word of Recall (9714707), then, with nothing in view,
``rest`` on the boards with no loss and ``emergency:wait`` on the boards with one in its place,
29 decisions, HP 393 -> 27 -> dead.  The 8 Potions of Healing were withheld by the finale's
reserve (healing_reserve, gate 30).

Recorded: tests/fixtures/n1b-429-lava-wait-1205 (tests/extract_n1b_429_lava_wait_1205_fixture.py).

DECLARED CONSTRUCTED: the floor visit is replayed from a fresh production policy primed with its
first board (9714602), each decision completed with the live key (the boards are live's).  The
second test builds its boards from the recorded ones: from 9714710 the player's own cell is plain
floor (terrain 1), so the same losses come with no ground to step off, and our own keys are posted.
"""
import tests  # noqa: F401 -- isolate live runtime files
# DECLARED CONSTRUCTED (2026-12-20): the max HP row of 80F+ and the level row of 45-49F taken as met
# for the recorded boards (tests/support/growth_rows.py); the boards themselves are unchanged.
from tests.support.growth_rows import setUpModule, tearDownModule  # noqa: F401,E402

import contextlib
import copy
import dataclasses
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import damaging_ground, ongoing_damage
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import REST_MACRO
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1b-429-lava-wait-1205"
FIRST_393 = 9714704   # HP 393, lava all around: the walk gate's *Destruction* (kept)
FLOOR_BESIDE = 9714707  # the first board with floor beside the lava (live: Word of Recall)
RECALL_WAIT = 9714710  # the first board of the Recall's countdown (live: rest)
DEATH = 9714845
PLAIN_FLOOR = 1        # TerrainDefinitions.jsonc FLOOR
LAVA_POOL = 85         # the deep lava pool under the player


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class N1b429LavaWait1205RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def start(self):
        policy = _policy(self.directory, self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        return policy

    def board(self, policy, raw, count, previous, *, floor_under_player=False):
        raw = copy.deepcopy(raw)
        if previous is not None:
            raw["_completed_operation_sequence"] = count
            raw["_completed_operation_owner"] = previous
        board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
        if floor_under_player:
            here = board.player.position
            board.grids[here] = dataclasses.replace(board.grids[here], terrain_id=PLAIN_FLOOR)
        return board

    @staticmethod
    def decide(policy, board):
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return policy.last_reason, key

    def test_the_record(self):
        """Live: from the Recall's countdown, rest and emergency:wait in turn on the lava to death."""
        waits = [self.live[turn] for turn in sorted(self.live) if turn >= RECALL_WAIT]
        self.assertEqual(len(waits), 29)
        self.assertEqual({reason for reason, _key in waits}, {"rest", "emergency:wait"})
        self.assertEqual(self.live[FIRST_393][0], "emergency:destruction:absorbed-power")
        self.assertEqual(self.boards[-1]["player"]["hp"], 27)

    def test_every_board_from_hp_393_steps_off_the_lava(self):
        """From HP 393 to the death, each board (the live keys posted before it): on 9714704, lava
        all around, the gate's own answer is kept (the crossing step leaves the heal, the escape
        and the fight first, as the module keeps a quaff there); from 9714707 on, the step '9'
        onto the floor the *Destruction* left at (11,13), never the Recall, a rest or a wait."""
        policy, previous, chosen = self.start(), None, {}
        for count, raw in enumerate(self.boards):
            board = self.board(policy, raw, count, previous)
            reason, key = self.decide(policy, board)
            chosen[raw["turn"]] = (reason, key, board)
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        self.assertEqual(chosen[FIRST_393][:2], ("emergency:destruction:absorbed-power", "mA3"))
        after = {turn: chosen[turn] for turn in chosen if turn >= FLOOR_BESIDE}
        self.assertEqual(len(after), 30)
        for turn, (reason, key, board) in after.items():
            with self.subTest(turn=turn, hp=board.player.hp, action=(reason, key)):
                self.assertEqual(board.grid_at(board.player.position).terrain_id, LAVA_POOL)
                self.assertEqual((reason, key), (damaging_ground.STEP_REASON, "9"))

    def test_a_loss_that_cannot_be_stepped_off_is_not_rested_through(self):
        """CONSTRUCTED: the same losses with plain floor under the player from the Recall's
        countdown on (our own keys posted).  The rest a loss broke is not sent again, and once
        three more of the episode's largest loss (49) would kill, every board drinks Healing
        (ongoing_damage ``heal_key``; the finale's reserve gives way) instead of the wait."""
        policy, previous, chosen = self.start(), None, []
        for count, raw in enumerate(self.boards):
            constructed = raw["turn"] >= RECALL_WAIT
            board = self.board(policy, raw, count, previous, floor_under_player=constructed)
            reason, key = self.decide(policy, board)
            if constructed:
                chosen.append((raw["turn"], board.player.hp, reason, key))
                previous = reason if key else None
                if key:
                    policy.confirm_key_posted(key)
            else:
                live_reason, live_key = self.live[raw["turn"]]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        rests = [row for row in chosen if row[3] == REST_MACRO]
        self.assertEqual(len(rests), 1, rests)
        broken = rests[0][0]
        for turn, hp, reason, key in chosen:
            with self.subTest(turn=turn, hp=hp, action=(reason, key)):
                if turn > broken:
                    self.assertNotEqual(key, REST_MACRO)
                if hp <= ongoing_damage.LETHAL_LOSSES * 49:
                    self.assertEqual(reason, ongoing_damage.HEAL_REASON)
                    self.assertTrue(key.startswith("q"), key)


if __name__ == "__main__":
    unittest.main()
