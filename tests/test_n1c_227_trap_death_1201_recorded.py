"""50F+: no walk steps out of the trap-detected area while a detection can be used now (n1-c
life-227, Angband 89F, 2026-12-01 11:27:21).

n1-c life-227 (Zombie Magic-Eater Lv48, HP 994, permanent speed +25) walked the deep_t1_verdict
LEAVE ladder (deep_teleport ``stuck_key``: the walk to a known stair or frontier) for a remembered
『ペロロジラ』: 233 ``stuck:deep-walk`` decisions from turn 12956616, 103 of them steps onto a cell
still CAVE_UNSAFE (the board's ``unsafe_rows``).  The verdict's rung is in the safe-now layer, above
me_powers' FLOOR occasion (its ``deep-undetected-step`` trigger) and the objectives layer's
deep_detection_rod ``key``, so neither was reached; the absorbed Rod of Detection and 95 Detect
Traps charges went unused.  At turn 12957612 the ★バック郷のスリング (TR_WARNING) warned of a step
onto (13,15) with no monster to blame (object/warning.cpp:521-537, a trap on the step): the executor
answered n (input_executor) and trap_warning latched the cell.  At turn 12957797 the step
(17,58) -> (16,59) entered a hidden evil rune with no warning (the 1 in 13 of warning.cpp:522): its
summons (『八岐大蛇』, a パワー・ワイアーム) and the curse's paralysis (spells-random.cpp
activate_ty_curse) killed it from HP 978.

The answer: policy_navigation ``_step_toward`` (the one walk every mover composes) asks
deep_detection_rod ``step_key`` before a 50F+ step onto a cell not trap-detected: the carried rod's
zap, else me_powers' ``deep-undetected-step`` cast, with their own gates; below the low-HP walk line
the walk's low-HP gate answers first.

Recorded (tests/extract_n1c_227_trap_death_1201_fixture.py): the 89F boards from the arrival
(12956039) to the death board, the live decisions and the absorbed-power lists of the town-arrival
checkpoint before the dive (12915273).

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, each decision
  completed with the live key: the boards are live's, so after a replayed cast the next board still
  shows the area undetected (the replay casts again where live walked);
* the absorbed-power lists are the town-arrival checkpoint's (the letters of the dive's later lists
  may differ);
* the revert replays with ``step_key`` answering None;
* both replays walk the leave as live did (``live_walk``: the stairs and the frontiers in one set,
  no take on arrival, no tour bound): the stairs first of 2026-12-01 sends the walk elsewhere, and
  this test is about the step gate on the steps live took.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_detection_rod, deep_t1_verdict, deep_teleport, healing_reserve
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy
from tests.test_deep_leave_stairs_first_1201_recorded import old_walk_order

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-227-trap-death-1201"
DEATH = 12957797
FIRST_UNDETECTED = 12957196   # the first stuck:deep-walk step onto a CAVE_UNSAFE cell
LOW_HP = 12957582             # HP 615/994 after the 古代万色ドラゴン: live drank the heal
WARNED = 12957612             # the second board of this turn shows the warning prompt
TRAP = Position(16, 59)
WARNED_CELL = Position(13, 15)
CAST = "me-power:" + deep_detection_rod.TRIGGER


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _target(cell, key):
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    return Position(cell.y + dy, cell.x + dx)


def _unsafe(raw, cell):
    row = raw["grid_map"]["unsafe_rows"][cell.y]
    return bool(int(row[cell.x // 4], 16) >> (cell.x % 4) & 1)


class N1c227TrapDeath1201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-89f.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        with cls.live_walk():
            cls.fixed = cls.replay()
            with mock.patch.object(deep_detection_rod, "step_key", lambda *args: None):
                cls.reverted = cls.replay(keep=True)

    @staticmethod
    def live_walk():
        """The leave walk live took (tests/test_deep_leave_stairs_first_1201_recorded
        ``old_walk_order``)."""
        stack = contextlib.ExitStack()
        for patch in old_walk_order():
            stack.enter_context(patch)
        return stack

    @classmethod
    def replay(cls, keep=False, until=None):
        """[(turn, cell, reason, key, verdict kind)] of every board (up to ``until``); ``keep``: the
        policy too."""
        directory = TemporaryDirectory()
        try:
            policy = _policy(Path(directory.name), cls.monrace)
            start = parse_snapshot(copy.deepcopy(cls.boards[0]), cls.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                       for kind, (_turn, rows) in cls.lists.items()}
            decided, previous, latched = [], None, None
            for count, (raw, live) in enumerate(zip(cls.boards, cls.live)):
                _sequence, turn, live_reason, live_key, _cell = live
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, cls.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided.append((turn, board.player.position, policy.last_reason, key,
                                deep_t1_verdict.report(policy, board).get("kind")))
                if turn == until:
                    break
                if keep and turn == WARNED and latched is None and decided[-1][1] == Position(13, 16) \
                        and any(m.startswith("本当にこのまま進むか") for m in raw.get("messages") or ()):
                    latched = (WARNED_CELL in policy._warning_refused_cells,
                               WARNED_CELL in policy._trap_warning_cells)
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
            cls.latched = latched if keep else getattr(cls, "latched", None)
            return decided
        finally:
            directory.cleanup()

    def at(self, decided, turn):
        return [row for row in decided if row[0] == turn][-1]

    # ------------------------------------------------------------ the record

    def test_the_record(self):
        self.assertEqual(len(self.boards), len(self.live))
        walks = [(raw, row) for raw, row in zip(self.boards, self.live) if row[2] == deep_teleport.STUCK_WALK_REASON]
        onto_unsafe = [row for raw, row in walks
                       if (target := _target(Position(*row[4]), row[3])) is not None and _unsafe(raw, target)]
        self.assertEqual((len(walks), len(onto_unsafe)), (233, 103))
        self.assertEqual(onto_unsafe[0][1], FIRST_UNDETECTED)
        last_raw, last = self.boards[-1], self.live[-1]
        self.assertEqual((last[1], last[2], last[3], last[4]), (DEATH, deep_teleport.STUCK_WALK_REASON, "9", [17, 58]))
        self.assertTrue(_unsafe(last_raw, TRAP))
        self.assertEqual(last_raw["player"]["hp"], 978)
        self.assertEqual(last_raw["visible_monsters"], [])
        # Neither the 八岐大蛇 nor the パワー・ワイアーム was known before the step (the rune summoned them).
        self.assertEqual({monster["name"] for monster in last_raw["detected_monsters"]}, {"ニーベルング"})
        # The warning (13,16) -> (13,15): refused, the player stays.
        warned = [raw for raw in self.boards if raw["turn"] == WARNED]
        self.assertEqual(len(warned), 2)
        self.assertIn("本当にこのまま進むか？[y/n]", warned[1]["messages"])
        self.assertEqual((warned[1]["player"]["y"], warned[1]["player"]["x"]), (13, 16))

    # ------------------------------------------------------------ the gate

    def test_the_death_board_detects_before_the_step(self):
        turn, cell, reason, key, kind = self.at(self.fixed, DEATH)
        self.assertEqual(cell, Position(17, 58))
        self.assertEqual(kind, deep_t1_verdict.LEAVE)
        self.assertTrue(reason.startswith(CAST), reason)
        self.assertNotIn(key, DIRECTION_KEYS.values())

    def test_the_first_undetected_leave_step_detects_before_the_step(self):
        _turn, _cell, reason, key, kind = self.at(self.fixed, FIRST_UNDETECTED)
        self.assertEqual(kind, deep_t1_verdict.LEAVE)
        self.assertTrue(reason.startswith(CAST), reason)
        self.assertNotIn(key, DIRECTION_KEYS.values())

    def test_below_the_low_hp_line_the_heal_comes_first(self):
        """Below the low-HP walk line the survival answer comes before the step gate.  Live drank a
        Potion of Healing (``item:heal``, the emergency ladder's heal-before-the-escape).  Since
        healing_reserve (supervisor 2026-12-03, rule (b)) this Magic-Eater at 89F with 6 of the
        finale's 30 Healing owned, no absorbed Healing (its cast rows are empty) and no instant
        death keeps the potion: the ladder's escape answers in its place, the absorbed *Destruction*
        -- still a survival answer ahead of the walk and its detection.  With ``withheld`` off the
        replay drinks the heal as live did."""
        _turn, _cell, reason, key, _kind = self.at(self.fixed, LOW_HP)
        self.assertEqual(reason, "emergency:destruction:deep-teleport:absorbed-power")
        self.assertNotIn(key, DIRECTION_KEYS.values())
        with self.live_walk(), mock.patch.object(healing_reserve, "withheld", lambda *args: False):
            _turn, _cell, reverted, _key, _kind = self.at(self.replay(until=LOW_HP), LOW_HP)
        self.assertEqual(reverted, "item:heal")

    def test_revert_steps_onto_the_trap(self):
        _turn, cell, reason, key, kind = self.at(self.reverted, DEATH)
        self.assertEqual((cell, reason, key, kind),
                         (Position(17, 58), deep_teleport.STUCK_WALK_REASON, "9", deep_t1_verdict.LEAVE))
        self.assertEqual(_target(cell, key), TRAP)
        _turn, _cell, reason, _key, _kind = self.at(self.reverted, FIRST_UNDETECTED)
        self.assertEqual(reason, deep_teleport.STUCK_WALK_REASON)

    def test_the_warned_cell_was_refused_and_latched(self):
        # Unchanged (the walk the live process took): the executor answered n and trap_warning
        # latched the cell no monster could be blamed for.
        self.assertEqual(self.latched, (True, True))


if __name__ == "__main__":
    unittest.main()
