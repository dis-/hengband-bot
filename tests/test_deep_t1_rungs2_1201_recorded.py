"""One owner of the walk on a 50F+ floor with a known T1: the verdict's facts are the floor's (n1-b
life-424 66F, the second stop of the day).

n1-b life-424 (Klackon Magic-Eater Lv37, HP 569, Angband 66F) was stopped by the owner-halt
``loop-detected`` at 2026-12-01 05:56:35 (turn 7612189), 6 minutes after a restart, HP full and no
hostile in view.  On the recorded floor the first alternation (7611637-7611809, 20 rounds until
nav:break-oscillation stepped a third way) was: at (33,121) プラネター was shown asleep by the
telepathy, the verdict read CARRY_ON and the 2026-11-17 approach stepped north ('1');
at (34,120), one step south, it was out of the telepathy's range, remembered inside its sensing
radius (t1_spell_range ``_sleep_holds``), read able to act, the verdict read LEAVE (no walk to a
use cell outside the band) and the leave's stuck walk stepped back ('9').  The verdict's facts
were the telepathy's of the moment, and two rungs (the combat layer's approach, the safe-now
leave) did not read the same commitment.  The tail of the stop (7611999-7612189: the approach,
seek-downstairs and stuck:deep-walk on (33..36,105..107)) is the same class after the
oscillation breaker moved the character; this fresh replay does not read the second target as
T1 there (declared below).

The answer (coordinator 2026-12-01): the verdict's commitment is kept on the floor's known T1s by
identity (deep_t1_verdict ``_facts``), changed only by another known T1, a board that shows one
awake or a line that may wake one (``_evidence``), an HP drop or no step; the approach does not
walk against a committed leave (threat_tiers ``_verdict_leaves``), the committed approach answers
at the safe-now rung before the descent and the explore, and the oscillation breaker gives the
committed walk (``oscillation_key``).

Recorded (tests/extract_deep_t1_rungs2_1201_fixture.py): the 66F boards from the arrival
(7611452) to the stop board, the live decisions (the last-decisions ring) and the absorbed-power
lists of the town-arrival checkpoint before the floor (7601324).

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board (partial
  state), each decision completed with the live key: the boards are live's, so the window shows
  the answer on each board, not the walk it would have made;
* from 7611891 on the replay diverges from live (the fresh policy reads グレート・ドラコリスク T2, not
  T1): the window ends at 7611841;
* the revert check puts back the commitment of 6c5d47fac5/8d64f3d78f (the acting set, LEAVE held
  against a walk only) and lets the approach walk against a leave.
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

from hengbot import deep_t1_verdict, deep_teleport, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "deep-t1-rungs2-1201"
WINDOW = (7611627, 7611841)
STOP = 7612189
PLANETAR = "プラネター"
MOVERS = {threat_tiers.APPROACH_REASON: "approach", deep_teleport.STUCK_WALK_REASON: "leave",
          "seek-downstairs": "descent", "approach-descent": "descent",
          "nav:break-oscillation": "break"}


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _target(cell, key):
    """The cell a walk (or tunnel) key aims at, else None."""
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    key = key.lstrip("T")
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    return Position(cell.y + dy, cell.x + dx)


class DeepT1Rungs21201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-66f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, last=WINDOW[1]):
        """{turn: (cell, reason, key, verdict kind)} of the boards to ``last``."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, previous = {}, None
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
                                    deep_t1_verdict.report(policy, board).get("kind"))
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        return decided

    def window(self, decided):
        return [decided[turn] for turn in sorted(decided) if WINDOW[0] <= turn <= WINDOW[1]]

    def test_the_record(self):
        live = [self.live[turn] for turn in sorted(self.live) if WINDOW[0] <= turn <= WINDOW[1]]
        approach = sum(reason == threat_tiers.APPROACH_REASON for reason, _key in live)
        stuck = sum(reason == deep_teleport.STUCK_WALK_REASON for reason, _key in live)
        self.assertGreaterEqual(approach, 15)
        self.assertGreaterEqual(stuck, 15)
        self.assertEqual(self.live[STOP], (threat_tiers.APPROACH_REASON, "8"))

    def test_one_owner_and_no_way_back(self):
        rows = self.window(self.replay())
        owners = [MOVERS[reason] for _cell, reason, _key, _kind in rows if reason in MOVERS]
        self.assertGreaterEqual(len(owners), 25)
        self.assertLessEqual(sum(1 for a, b in zip(owners, owners[1:]) if a != b), 1)
        # The verdict holds through the telepathy's edge: the same kind on every board.
        self.assertEqual({kind for _cell, _reason, _key, kind in rows if kind is not None},
                         {deep_t1_verdict.LEAVE})
        # No two cells the replay walks between: from A to B and from B back to A.
        aims = {}
        for cell, reason, key, _kind in rows:
            if reason in MOVERS and key:
                aims.setdefault(cell, set()).add(_target(cell, key))
        for cell, targets in aims.items():
            for target in targets:
                self.assertNotIn(cell, aims.get(target, set()), (cell, target))

    def test_revert_alternates(self):
        def acting_only(policy, snapshot, found):
            return found
        with mock.patch.object(deep_t1_verdict, "_committed", acting_only), \
                mock.patch.object(threat_tiers, "_verdict_leaves", lambda *args: False):
            rows = self.window(self.replay())
        owners = [MOVERS[reason] for _cell, reason, _key, _kind in rows if reason in MOVERS]
        self.assertGreaterEqual(sum(1 for a, b in zip(owners, owners[1:]) if a != b), 10)


if __name__ == "__main__":
    unittest.main()
