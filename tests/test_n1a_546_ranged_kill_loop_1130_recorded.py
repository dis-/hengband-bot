"""n1-a life-546 (Amberite Rogue CL46, Angband 58F), 2026-11-30 23:32: a winning volley stopped as a loop.

On the 58F floor (build 92ec893b8) the character killed a ショゴス and a 星の精 at (10,14) that
忍耐強きもの『イブ=ツトゥル』 (race 706: NEVER_MOVE, REGENERATE, FORCE_MAXHP 55d55 = 3025 HP, AC 100,
summoner) had summoned at (5,10), then shot it as the caster named casting
(summon_response ``caster_shot_key``, ``summoner:ranged-kill:named-caster``, owner 2026-11-04 rule
1): 'fr*t5' from (9,14), a step, 'fr7' from (8,13).  37 bolts in 72 game turns (95 -> 58), nearly
every board 「クロスボウの矢 ... が忍耐強きもの『イブ=ツトゥル』に命中した。」, its health band from
unhurt to badly wounded, the health bar from 10 stars to 2.  The driver's cell window (40 decisions
on at most 6 cells, cli ``_is_looping``) counted every shot, as the reason is no stationary row
(reasons.py; only ``ranged:`` shots are), and stopped the bot at (8,13): loop-detected, confined to
(8,13) (9,14) (10,14).  The window's catch of n1-c life-216's 40 bolts on a glass wall
(2026-11-18, line_of_fire ``player_path``) is the same rule without a hit.

The fight was winnable: the worn crossbow fires 1.49 bolts a player action at speed +25 (332
expected damage per 10 game turns at its AC); the race regains 2 x 3025 / 100 = 60 HP every 100
game turns (hpmp/hp-mp-regenerator.cpp regenerate_monsters), 6 per 10 game turns.  At the stop
about 10 more landed bolts were needed (the band's upper bound 726 HP); 58 were carried.

Pinned (ranged_progress):
- ``shot_landed``: a board on the same cell under an attack reason that reports the previous shot
  hit is no confined decision.  The recorded run is not stopped; the guard without the rule stops
  it on the live stop board.
- DECLARED CONSTRUCTED (the glass): the same boards with the hit lines taken away, as bolts that
  stop on glass print none, are still stopped.
- ``finishable``: a never-moving summoner the carried rounds cannot kill before it regenerates is
  not shot by the named-caster rule; the floor-avoidance ladder's immobile-summoner answer walks
  away (owner 2026-11-02).  DECLARED CONSTRUCTED: the bolt stack set to 20 from the first shot board
  on (20 x about 64 expected damage < 3025 HP); the same boards with the full stack keep shooting.

Recorded (tests/extract_n1a_546_ranged_kill_loop_1130_fixture.py): the first board of every game
turn decided on from the 58F arrival (turn 9565291) to the stop (9565878), and the live decisions.
DECLARED CONSTRUCTED as in tests/test_loop_false_positives_1129_recorded.py: the floor is replayed
from a fresh production policy primed with its arrival board, every decision completed with the
live key.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from collections import deque
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import cli, ranged_progress, summon_response
from hengbot.loop_detection import LOOP_WINDOW
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-ranged-kill-loop-1130"
YIBB = 706
FIRST_SHOT, STOP = 9565806, 9565878
SHOT_CELL = Position(8, 13)
CASTER_SHOT = summon_response.CASTER_SHOT_REASON
AVOID = "explore:avoid-immobile-summoner"
BOLTS = "クロスボウの矢"
FEW_BOLTS = 20


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class _Floor:
    def __init__(self, monrace):
        self.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        self.live = {}
        for turn, reason, key, _sequence in json.loads(_xz("live-decisions.json.xz")):
            if reason != "loop-detected":
                self.live.setdefault(turn, (reason, key))
        self.monrace = monrace

    def policy(self, directory):
        policy = _policy(Path(directory), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        return policy

    def replay(self, policy, *, first=None, last=None, change=None, index=0, previous=None):
        """Yield (board, key, reason) of each recorded board, completed with the live key."""
        for raw in self.boards:
            if (first is not None and raw["turn"] < first) or (last is not None and raw["turn"] > last):
                continue
            raw = copy.deepcopy(raw)
            if change is not None:
                change(raw)
            index += 1
            if previous is not None:
                raw["_completed_operation_sequence"] = index
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            yield board, key, policy.last_reason
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)


class _CellWindow:
    """The driver's cell loop guard as cli's dungeon loop runs it (recent_cells, the window)."""

    def __init__(self, *, landed_rule=True, strip_hits=False):
        self.recent = deque(maxlen=LOOP_WINDOW * 4)
        self.position = self.player = None
        self.landed_rule, self.strip_hits = landed_rule, strip_hits
        self.stopped = None

    def feed(self, policy, board, key, reason):
        if self.strip_hits:
            board = replace(board, messages=tuple(
                message for message in board.messages
                if not ranged_progress.shot_landed(replace(board, messages=(message,)))))
        with contextlib.ExitStack() as stack:
            if not self.landed_rule:
                stack.enter_context(mock.patch.object(cli.ranged_progress, "shot_landed",
                                                      return_value=False))
            applies = cli._cell_loop_guard_applies(board, reason, self.position, self.player, key, policy)
        self.position, self.player = board.player.position, board.player
        if not applies:
            self.recent.clear()
            return
        self.recent.append((board.floor_key, board.player.position.y, board.player.position.x))
        if self.stopped is None and cli._is_looping(self.recent, window=LOOP_WINDOW):
            self.stopped = board.turn


def _few_bolts(raw):
    if raw["turn"] >= FIRST_SHOT:
        for item in raw["inventory"]:
            if BOLTS in item.get("name", ""):
                item["count"] = FEW_BOLTS


def _yibb(board):
    return next(monster for monster in board.visible_monsters if monster.race_id == YIBB)


class RangedKillLoop546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.floor = _Floor(cls.monrace)
        cls.directory = TemporaryDirectory()
        cls.policy = cls.floor.policy(cls.directory.name)
        cls.windows = {"fixed": _CellWindow(), "reverted": _CellWindow(landed_rule=False),
                       "glass": _CellWindow(strip_hits=True)}
        cls.decided, cls.count = [], 0
        for board, key, reason in cls.floor.replay(cls.policy):
            # The driver's window read the live decisions: off the volley the fresh replay
            # searches on two boards where the live bot stepped ((10,14) and (9,14)).
            live_reason, live_key = cls.floor.live[board.turn]
            for window in cls.windows.values():
                window.feed(cls.policy, board, live_key, live_reason)
            cls.decided.append((board, key, reason))
        # The policy as it stood before the first shot board, for the constructed stack.
        cls.policy_before = cls.floor.policy(cls.directory.name)
        for _decision in cls.floor.replay(cls.policy_before, last=FIRST_SHOT - 1):
            cls.count += 1
        before = [raw["turn"] for raw in cls.floor.boards if raw["turn"] < FIRST_SHOT]
        reason, key = cls.floor.live[before[-1]]
        cls.previous = reason if key else None

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def _volley(self):
        return [row for row in self.decided if row[0].turn >= FIRST_SHOT]

    def test_the_replay_is_the_record(self):
        at_cell = [row for row in self._volley() if row[0].player.position == SHOT_CELL]
        self.assertEqual(len(at_cell), 34)
        for board, key, reason in at_cell:
            with self.subTest(turn=board.turn):
                self.assertEqual((reason, key), self.floor.live[board.turn])
                self.assertEqual((reason, key), (CASTER_SHOT, "fr7"))
        landed = [board.turn for board, _key, _reason in self._volley() if ranged_progress.shot_landed(board)]
        self.assertGreaterEqual(len(landed), 25)

    def test_the_fight_could_be_finished(self):
        for board in (self._volley()[0][0], self.decided[-1][0]):
            with self.subTest(turn=board.turn):
                target = _yibb(board)
                self.assertTrue(ranged_progress.finishable(self.policy, board, target))
        target = _yibb(self.decided[-1][0])
        self.assertEqual(target.hp, 726)  # badly wounded: at most 24% of 3025
        self.assertEqual(ranged_progress.regeneration_per_10_game_turns(
            target.max_hp, self.monrace[YIBB].flags), 6.0)

    def test_a_hitting_volley_is_no_loop(self):
        self.assertIsNone(self.windows["fixed"].stopped)
        # The guard without the rule stops it on the live stop board.
        self.assertEqual(self.windows["reverted"].stopped, STOP)

    def test_a_volley_that_hits_nothing_is_still_a_loop(self):
        # DECLARED CONSTRUCTED: the hit lines taken away (bolts stopping on glass print none).
        self.assertIsNotNone(self.windows["glass"].stopped)

    def test_an_unfinishable_summoner_is_left_not_shot(self):
        # DECLARED CONSTRUCTED: 20 bolts from the first shot board on.
        policy = copy.deepcopy(self.policy_before)
        decided = list(self.floor.replay(policy, first=FIRST_SHOT, change=_few_bolts,
                                         index=self.count, previous=self.previous))
        unfinishable = [(board, key, reason) for board, key, reason in decided
                        if not ranged_progress.finishable(policy, board, _yibb(board))]
        self.assertGreaterEqual(len(unfinishable), 20)
        for board, key, reason in unfinishable:
            with self.subTest(turn=board.turn):
                self.assertNotEqual(reason, CASTER_SHOT)
                self.assertFalse(key.startswith("f"), key)
        self.assertIn(AVOID, {reason for board, _key, reason in unfinishable
                              if board.player.position == SHOT_CELL})


if __name__ == "__main__":
    unittest.main()
