"""A held approach with no step gives way to the leave (n1-b life-424 90F, the fourth stop of the
day), and no second turn back between two movers (deep_turnback).

n1-b life-424 (Klackon Magic-Eater Lv41, HP 649, Angband 90F) was stopped by the owner-halt
``loop-detected`` at 2026-12-01 13:40:04 (turn 11955933), HP full, no hostile in view, tier T3.
From turn 11955752 the character walked between (26,136) and (27,135) (sometimes (25,135)): at
(26,136) the T1 (race 1191) was shown asleep, the verdict read ``CARRY_ON`` (deep-t1:asleep) and
the approach to a *Destruction* stepped '1' (or '7'); at (27,135) it was not shown, its sleep
could no longer be assumed (t1_spell_range ``_sleep_holds``), the raw verdict was ``LEAVE``
(leave-no-safe-approach: the zone refused every approach step) and ``_committed`` held the
committed ``CARRY_ON`` (deep-t1:approach-held) for the approach under way, although that approach
(threat_tiers ``remembered_approach_key``) had no step: the rungs below answered ('9' explore,
breakout:seek-frontier, stuck:deep-walk) and stepped back, 40 decisions.

The answer: the committed ``CARRY_ON`` is held against the leave only while the approach has a
step on the board (threat_tiers ``approach_has_step``); with none the leave answers and is
committed, and ``leave-held`` keeps it on the cell where the T1 is shown asleep again.  The
backstop for boards no recording holds: policy_navigation ``_step_toward`` asks deep_turnback
``step_key``, which refuses a second turn back between two movers under the same facts.

Recorded (tests/extract_n1b_424_90f_loop_1201_fixture.py): the 90F boards from the arrival
(11950661) to the stop board, the live decisions and the absorbed-power lists of the town-arrival
checkpoint before the dive (11901923).

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, each decision
  completed with the live key: the boards are live's, so the window shows the answer on each
  board, not the walk it would have made;
* me_powers' "new-floor" trigger answers False: the live boards never show the replay's own
  arrival casts, so the replay cast Detect Evil on 280 boards where live walked and never reached
  the approach (the live process cast it on arrival);
* the revert holds the committed ``CARRY_ON`` on the approach memory alone
  (``approach_has_step`` read as ``approach_committed``, the code before this change);
* the guard's test feeds deep_turnback ``step_key`` the four steps on two recorded boards;
* the tests here replay the leave walk as live walked it (``old_order``,
  tests/test_deep_leave_stairs_first_1201_recorded ``old_walk_order``): the stairs first of
  2026-12-01 walks the floor's earlier leave elsewhere, and no approach is under way by the stop's
  stretch (the property test replays the floor with the current walk).
* (2026-12-03, meal.py) the meal is held to one bite per hunger: the recorded floor ate one item
  each time it turned hungry (turns 11951853, 11953552, 11955055, 'Ea') and the replay posts the
  live keys, so the meal it starts is never eaten and every quiet board after the third hunger
  would read survival:eat; ``meal.continues`` answers False inside ``replay`` only.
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

from hengbot import deep_t1_verdict, deep_teleport, deep_turnback, me_powers, meal, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy
from tests.test_deep_leave_stairs_first_1201_recorded import old_walk_order

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-90f-loop-1201"
WINDOW = (11955752, 11955933)
STOP = 11955933
A, B, B2 = Position(26, 136), Position(27, 135), Position(25, 135)


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _target(cell, key):
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    key = (key or "").lstrip("T")
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    return Position(cell.y + dy, cell.x + dx)


def _no_new_floor():
    trigger = me_powers.TRIGGERS["new-floor"]
    return mock.patch.dict(me_powers.TRIGGERS, {"new-floor": me_powers.Trigger(
        trigger.name, trigger.occasions, lambda ctx, power: False, trigger.takes_fallback)})


class N1b42490fLoop1201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-90f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, last=STOP, keep=False, old_order=False):
        """{turn: (cell, reason, key, verdict reason)} of the boards to ``last``; ``keep``: and
        (policy, {turn: board}); ``old_order``: the leave walked as live walked it."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, parsed, previous = {}, {}, None
        with _no_new_floor(), contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(meal, "continues", lambda _policy, _snapshot: False))
            for patch in old_walk_order() if old_order else ():
                stack.enter_context(patch)
            for count, raw in enumerate(self.boards):
                if raw["turn"] > last:
                    break
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided[raw["turn"]] = (board.player.position, policy.last_reason, key,
                                        deep_t1_verdict.report(policy, board).get("reason"))
                if keep:
                    parsed[raw["turn"]] = board
                live_reason, live_key = self.live[raw["turn"]]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return (decided, policy, parsed) if keep else decided

    def window(self, decided):
        return {turn: row for turn, row in decided.items() if WINDOW[0] <= turn <= WINDOW[1]}

    def test_the_record(self):
        tail = [(turn, *self.live[turn]) for turn in sorted(self.live) if WINDOW[0] <= turn <= WINDOW[1]]
        forth = [row for row in tail if row[1] == threat_tiers.APPROACH_REASON]
        back = [row for row in tail if row[1] != threat_tiers.APPROACH_REASON]
        self.assertGreaterEqual((len(forth), len(back)), (17, 17))
        self.assertEqual({key for _turn, _reason, key in forth}, {"1", "7"})
        self.assertEqual({reason for _turn, reason, _key in back},
                         {"explore", "breakout:seek-frontier", deep_teleport.STUCK_WALK_REASON})

    def test_the_held_approach_without_a_step_gives_way_to_the_leave(self):
        window = self.window(self.replay(old_order=True))
        away = [row for row in window.values() if row[0] in (B, B2)]
        home = [row for row in window.values() if row[0] == A]
        self.assertGreaterEqual((len(away), len(home)), (15, 15))
        self.assertTrue(all(row[3] == deep_t1_verdict.PREFIX + "leave-no-safe-approach" for row in away), away)
        # After the first leave the cell where the T1 is shown asleep keeps it (leave-held).
        first = min(turn for turn, row in window.items() if row[0] in (B, B2))
        later = [row for turn, row in window.items() if turn > first and row[0] == A]
        self.assertTrue(later)
        self.assertTrue(all(row[3] == deep_t1_verdict.PREFIX + "leave-held" for row in later), later)
        self.assertNotIn(threat_tiers.APPROACH_REASON, {row[1] for row in later})
        # From the first leave on, no walk from one cell back to the cell a walk came from.
        aims = {}
        for turn, (cell, _reason, key, _verdict) in window.items():
            if turn >= first and (target := _target(cell, key)) is not None:
                aims.setdefault(cell, set()).add(target)
        for cell, targets in aims.items():
            for target in targets:
                self.assertNotIn(cell, aims.get(target, set()), (cell, target))

    def test_revert_holds_the_approach_without_a_step(self):
        with mock.patch.object(threat_tiers, "approach_has_step", threat_tiers.approach_committed):
            window = self.window(self.replay(old_order=True))
        away = [row for row in window.values() if row[0] in (B, B2)]
        self.assertTrue(all(row[3] == deep_t1_verdict.PREFIX + "approach-held" for row in away), away)
        self.assertNotIn(threat_tiers.APPROACH_REASON, {row[1] for row in away})
        home = [row for row in window.values() if row[0] == A]
        self.assertTrue(all(row[1] == threat_tiers.APPROACH_REASON and _target(A, row[2]) in (B, B2)
                            for row in home), home)

    def test_the_guard_refuses_the_second_turn_back(self):
        _decided, policy, boards = self.replay(keep=True, old_order=True)
        at_a = [board for turn, board in sorted(boards.items()) if WINDOW[0] <= turn and board.player.position == A]
        at_b = [board for turn, board in sorted(boards.items()) if WINDOW[0] <= turn and board.player.position == B]
        setattr(policy, deep_turnback.MEMORY, None)
        steps = ((at_a[0], B, threat_tiers.APPROACH_REASON), (at_b[0], A, "explore"),
                 (at_a[1], B, threat_tiers.APPROACH_REASON))
        for board, step, reason in steps:
            policy.last_reason = reason
            self.assertIsNone(deep_turnback.step_key(policy, board, step))
        policy.last_reason = "explore"
        refused = deep_turnback.step_key(policy, at_b[1], A)
        self.assertIsNotNone(refused)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_RECALL_REASON)
        # One watched mover walking on and back by itself (the same reason both ways) is refused on
        # the second lap too (2026-12-02, n1-c life-228 83F); its first lap is free.
        setattr(policy, deep_turnback.MEMORY, None)
        for board, step in ((at_a[2], B), (at_b[2], A), (at_a[3], B)):
            policy.last_reason = deep_teleport.STUCK_WALK_REASON
            self.assertIsNone(deep_turnback.step_key(policy, board, step))
        policy.last_reason = deep_teleport.STUCK_WALK_REASON
        self.assertIsNotNone(deep_turnback.step_key(policy, at_b[3], A))
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_RECALL_REASON)
        # A mover no rule watches (the explore) is left to the loop guard as before.
        setattr(policy, deep_turnback.MEMORY, None)
        for board, step in ((at_a[2], B), (at_b[2], A), (at_a[3], B), (at_b[3], A)):
            policy.last_reason = "explore"
            self.assertIsNone(deep_turnback.step_key(policy, board, step))


if __name__ == "__main__":
    unittest.main()
