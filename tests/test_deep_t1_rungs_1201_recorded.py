"""The rungs that move the character for a known 50F+ T1 ask the one verdict (n1-b life-424 77F).

n1-b life-424 (Klackon Magic-Eater Lv37, HP 514, permanent speed +8, Angband 77F) was stopped by
the owner-halt ``loop-detected`` at 2026-12-01 03:53:34 (turn 6800947), with HP full and no
hostile in view: the last 120 decisions were destruction-loot:fetch-frontier 59,
sensed-t1:approach-destruction 35, destruction-loot:fetch 7 and stuck:deep-walk 5.  The verdict
(deep_t1_verdict) was CARRY_ON on every board: the T1s known (ソーシャルディスタンスの王者『リー・ナス』,
銀ライネル, ...) were all asleep, and the 2026-11-17 approach to a sleeping T1 owned the floor.  At
the use cell (41,21) the use was due and destruction_loot fetched first (owner 2026-11-17 「価値の
高い品は先に拾ってから撃つ」): toward a frontier 20 cells off, the step '8' to (40,21), out of reach,
where the begun fetch was past its bound (``DECISIONS_MAX``, ``continue_fetch``) and the approach
stepped '2' back; the ping-pong guard's livelock leave answered stuck:deep-walk in between.  The
same 111 boards decide the same keys on 3ca7fe41b0 and e835e262a: an old hole, not a regression of
the verdict.

The answer (coordinator 2026-12-01): an approach committed on the floor visit comes before any loot
(deep_t1_verdict ``loot_first``: threat_tiers ``approach_committed``), and the stuck escape's walk
yields to a committed walk with a step (``committed_walk_key``).

Recorded (tests/extract_deep_t1_rungs_1201_fixture.py): the 77F boards from the arrival (6800481)
to the stop board, the live decisions and the absorbed-power lists of the town-arrival checkpoint
before the floor (6751182).

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board (partial
  state), each decision completed with the live key: the boards after a replayed use are the live
  ones (live fetched instead), so the window shows the answer on each board, not the walk it
  would have made;
* the revert check puts back the verdict-only ``loot_first`` of 6c5d47fac5;
* the powered *Destruction* (destruction_use ``_powered_ready``, owner 2026-12-12) is unready on
  every board but the one a test names (``ready_at``): the replay posts the live keys, so a
  replayed cast never flashes and the board after it is the asking rung's own fallback; with it
  ready on every board the window alternates cast / approach.  The answers above are those of the
  powered cast unready; on 6800780 (the approach's '2' toward the use cell, the sleeping T1s
  『リー・ナス』 at 15 and 銀ライネル at 14, nothing spared within 22) it is cast instead.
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

from hengbot import deep_t1_verdict, deep_teleport, destruction_loot, destruction_use, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "deep-t1-rungs-1201"
FIRST_USE_CELL, LOOP_START, STOP = 6800501, 6800784, 6800947
USE_CELL = Position(41, 21)
APPROACH = threat_tiers.APPROACH_REASON
FETCHES = (destruction_loot.FETCH_REASON, destruction_loot.FRONTIER_REASON)
# The approach's step toward the use cell with the sleeping T1s at 14 and 15 (owner 2026-12-12).
POWERED_BOARD = 6800780
UNREADY = -1  # no board: the powered *Destruction* unready on the whole replay
READY = destruction_use._powered_ready


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _family(reason):
    if reason == APPROACH:
        return "approach"
    if reason in FETCHES:
        return "fetch"
    if reason == deep_teleport.STUCK_WALK_REASON:
        return "stuck"
    return None


class DeepT1Rungs1201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-77f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, ready_at=UNREADY):
        """{turn: (cell, reason, key, verdict kind)} of every board of the floor; the powered
        *Destruction* ready on board ``ready_at`` only (DECLARED CONSTRUCTED, above)."""
        patcher = mock.patch.object(destruction_use, "_powered_ready",
                                    lambda policy, snapshot: snapshot.turn == ready_at and READY(policy, snapshot))
        patcher.start()
        self.addCleanup(patcher.stop)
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
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            verdict = deep_t1_verdict.report(policy, board)
            decided[raw["turn"]] = (board.player.position, policy.last_reason, key, verdict.get("kind"))
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        return decided

    def test_the_record(self):
        self.assertEqual(self.live[STOP], (destruction_loot.FRONTIER_REASON, "9"))
        tail = [self.live[turn][0] for turn in sorted(self.live) if turn >= LOOP_START]
        self.assertGreaterEqual(sum(reason in FETCHES for reason in tail), 15)
        self.assertGreaterEqual(tail.count(APPROACH), 12)

    def test_the_approach_comes_before_any_fetch(self):
        decided = self.replay()
        self.assertTrue(all(kind == deep_t1_verdict.CARRY_ON for _cell, _r, _k, kind in decided.values()
                            if kind is not None))
        families = [_family(reason) for _cell, reason, _key, _kind in decided.values()]
        # No fetch and no stuck walk on the floor: the approach owns every walk.
        self.assertNotIn("fetch", families)
        self.assertNotIn("stuck", families)
        owning = [family for family in families if family is not None]
        self.assertLessEqual(sum(1 for a, b in zip(owning, owning[1:]) if a != b), 1)
        # On the use cell the use is made (live fetched there).
        for turn in (FIRST_USE_CELL, LOOP_START):
            cell, reason, key, _kind = decided[turn]
            self.assertTrue(reason.startswith("emergency:destruction"), (turn, reason))
            self.assertEqual(key, "mA3")
        self.assertEqual(decided[LOOP_START][0], USE_CELL)

    def test_revert_alternates(self):
        def verdict_only(policy, snapshot):
            found = deep_t1_verdict.verdict(policy, snapshot)
            return found is None or found.kind not in (deep_t1_verdict.DESTROY, deep_t1_verdict.LEAVE)
        with mock.patch.object(deep_t1_verdict, "loot_first", verdict_only):
            decided = self.replay()
        # The fetch comes first on the use cells (the alternation's first half).  The one-step
        # fetch past destruction_loot's bound that made the second half is closed on its own since
        # 2026-12-01 (destruction_loot ``_hunt_key`` asks ``DECISIONS_MAX``, n1-b life-424 81F).
        for turn in (FIRST_USE_CELL, 6800584):
            self.assertIn(decided[turn][1], FETCHES, turn)

    def test_the_powered_cast_in_place_of_the_approach(self):
        """Owner 2026-12-12 (「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる危険な
        モンスターを消す」): the sleeping T1s the approach walks toward are within the powered radius
        18 and nothing spared is within 22: the powered *Destruction* is cast there."""
        unready = self.replay()
        self.assertEqual(unready[POWERED_BOARD][1:3], (APPROACH, "2"))
        ready = self.replay(ready_at=POWERED_BOARD)
        self.assertEqual(ready[POWERED_BOARD][1:3], ("emergency:destruction:powered", "UA3"))
        self.assertEqual(ready[POWERED_BOARD][3], deep_t1_verdict.CARRY_ON)


if __name__ == "__main__":
    unittest.main()
