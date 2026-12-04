"""The pack's choke owner does not pull the walk back on a 50F+ floor where the free attacks win
(n1-a life-546 90F, the eighth 50F+ two-owner walk in eight days).

n1-a life-546 (Rogue Lv50, HP 1129, permanent speed +26, Angband 90F, build bot-3e2db6eca) was
stopped by the owner-halt ``loop-detected`` at 2026-12-04 05:46:47 (turn 12422487).  It had dug a
pocket (anaguma, the tunnel (37,13)-(37,12)-(38,11)-(37,10)-(38,9)) and held its end; a pack of
シャウラス・リーパー (race 1234, L33, speed +5, two 3d13 blows, FRIENDS) stood awake at the tunnel's
mouth, 12-16 of them perceived, none a T1 (the verdict None throughout, the tier T3).  From the end
(38,9) one reaper was in view: the detected choke (policy ``_detected_threat_preparation_key``)
handed the board to the visible channel, which has no swarm for one converging monster, so the walk
(seek-loot, then the stuck walk ``stuck:deep-walk``) stepped '9' to (37,10); there no reaper was in
view and the detected choke stepped '1' back to its choke.  Pack animals keep out of a corridor
while the player's HP is high (monster-sweep-grid.cpp HidingMoveGridDecider), so the choke waited
for a pack that did not come, and the turn-back guard (deep_turnback) read only boards with a T1.

The answer (2026-12-04): one 50F+ answer to "walk on, or hold a choke here", deep_t1_verdict
``walk_on``: the verdict moves the character, or the free attacks win the pack (threat_tiers
``tier_of`` T3); the pack's choke owners (the detected choke, the visible swarm choke and its held
plan) ask it and give way.  The backstop: deep_turnback reads every board in the verdict's scope,
a T1 known or not.

Recorded (tests/extract_n1a_546_90f_choke_1204_fixture.py): the 90F boards from the arrival
(12421511) to the stop board and the live decisions.

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, each decision
  completed with the live key: the boards are live's, so the window shows the answer on each
  board, not the walk it would have made (the first boards differ from live's: the fresh policy
  casts its periodic realm spells there, and the replay reaches the pocket and its hold as live
  did);
* the revert answers ``walk_on`` False (the choke owners as before) and reads the turn-back
  guard's scope as before (a T1 known);
* the guard's test feeds deep_turnback ``step_key`` live's lap steps on the recorded boards.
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

from hengbot import deep_t1_verdict, deep_teleport, deep_turnback, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-90f-choke-1204"
# From the last kill's drop (12422278) to the stop board.
WINDOW = (12422278, 12422487)
END, MOUTH = Position(38, 9), Position(37, 10)
CHOKE_REASONS = ("detected:prepare-choke", "detected:hold-choke")


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _target(cell, key):
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    key = (key or "").lstrip("T")
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    return Position(cell.y + dy, cell.x + dx)


def _old_applies(policy, snapshot):
    return (deep_t1_verdict.in_scope(policy, snapshot)
            and deep_t1_verdict.verdict(policy, snapshot) is not None)


def revert():
    """Before this change: no choke owner asks ``walk_on``, the guard reads only boards with a T1."""
    return (mock.patch.object(deep_t1_verdict, "walk_on", lambda policy, snapshot, hostiles: False),
            mock.patch.object(deep_turnback, "_applies", _old_applies))


class N1a54690fChoke1204RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-90f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls._replays = {}

    def replay(self, last=WINDOW[1], keep=False, reverted=False):
        """{turn: (cell, reason, key, tier)} of the boards to ``last``; ``keep``: and
        (policy, {turn: board})."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        decided, parsed, previous = {}, {}, None
        with contextlib.ExitStack() as stack:
            for patch in revert() if reverted else ():
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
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
                tier = None
                if WINDOW[0] <= raw["turn"]:
                    tier = threat_tiers.tier_of(policy, board, policy._perceived_hostiles(board))
                decided[raw["turn"]] = (board.player.position, policy.last_reason, key, tier)
                if keep:
                    parsed[raw["turn"]] = board
                live_reason, live_key = self.live[raw["turn"]]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return (decided, policy, parsed) if keep else decided

    def window(self, reverted=False):
        if reverted not in self._replays:
            type(self)._replays[reverted] = self.replay(reverted=reverted)
        return {turn: row for turn, row in self._replays[reverted].items() if WINDOW[0] <= turn}

    def test_the_record(self):
        lap = [(turn, *self.live[turn]) for turn in sorted(self.live) if WINDOW[0] <= turn <= WINDOW[1]]
        back = [row for row in lap if row[1] == "detected:prepare-choke" and row[2] == "1"]
        on = [row for row in lap if row[1] in (deep_teleport.STUCK_WALK_REASON, "seek-loot") and row[2] == "9"]
        self.assertGreaterEqual((len(back), len(on)), (30, 30))

    def test_the_walk_is_not_pulled_back(self):
        window = self.window()
        # The free attacks win the pack on every board of the window.
        self.assertTrue(all(row[3] == threat_tiers.T3 for row in window.values()), window)
        self.assertFalse([row for row in window.values() if row[1] in CHOKE_REASONS], window)
        # No step from the pocket's mouth back to its end: the choke's '1'.
        self.assertFalse([turn for turn, row in window.items()
                          if row[0] == MOUTH and _target(row[0], row[2]) == END], window)

    def test_revert_pulls_the_walk_back(self):
        window = self.window(reverted=True)
        back = [turn for turn, row in window.items()
                if row[0] == MOUTH and row[1] == "detected:prepare-choke" and _target(row[0], row[2]) == END]
        self.assertGreaterEqual(len(back), 30)

    def test_the_guard_refuses_the_second_lap_with_no_t1(self):
        def answers(reverted):
            with contextlib.ExitStack() as stack:
                for patch in revert() if reverted else ():
                    stack.enter_context(patch)
                _decided, policy, boards = self.replay(keep=True, reverted=reverted)
                setattr(policy, deep_turnback.MEMORY, None)
                found = []
                for turn in sorted(boards):
                    if turn < WINDOW[0]:
                        continue
                    board, (reason, key) = boards[turn], self.live[turn]
                    step = _target(board.player.position, key)
                    if step is None or key.startswith("T") or reason == "melee":
                        continue
                    self.assertEqual(deep_t1_verdict._facts(policy, board), frozenset())
                    policy.last_reason = reason
                    found.append((turn, deep_turnback.step_key(policy, board, step), policy.last_reason))
                return found

        refused = [row for row in answers(False) if row[1] is not None]
        self.assertTrue(refused)
        self.assertEqual(refused[0][2], deep_teleport.STUCK_RECALL_REASON)
        self.assertFalse([row for row in answers(True) if row[1] is not None])


if __name__ == "__main__":
    unittest.main()
