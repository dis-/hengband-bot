"""A finale hold for want of a melt reads the absorbed wand list again, so a charge that came back
is used, not a hold without end (n1-e life-022, Angband 99F, 2026-12-21 19:48:37 and 20:03:06,
stationary:exhausted:angband-finale:hold).

n1-e life-022 (Magic-Eater, Lv50, HP 1128) fought Oberon on 99F.  The melts spent the absorbed
Stone to Mud, and the wand list last shown read it 0 (the battle dropped (9,116) as "no-melt" at
turn 6385876).  At (12,87), turn 6387778, Oberon was shown 20 cells east at (11,107)/(12,107);
every stand on his rays was behind a wall ("around-melt-unavailable"), no walk closed in, and the
battle held with '5' for 1000 game turns, full HP, nothing in view.  The absorbed charges come back
with game time (hpmp/hp-mp-regenerator.cpp regenmagic), but the count is read only from a list
the game shows (me_capability ``charges``), and no list was shown while it held: the stationary
bound stopped the run twice, a restart did not cure it.

Fixture finale-hold-melt-n1e-022-1221 (tests/extract_n1e_022_finale_hold_melt_1221_fixture.py):
the 99F player_turn boards of the second stop's capture, replayed in order on one policy,
open-loop.  DECLARED, as the live process: ``_me_power_resume_reads`` on (cli.py).  DECLARED
RECONSTRUCTED: the device lists of tests/support/finale_416 (the snapshots carry none), the
wand list shown at turn 6385876 with Stone to Mud at 0.  DECLARED CONSTRUCTED: the browse's answer
(the list the executor reads after ``bB``) shows Stone to Mud at 1: from 6385876 to the hold's
first board is 1902 game turns, the slowest regeneration of one charge out of a rest
(``MELT_REREAD_GAME_TURNS``' comment).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale_battle, finale_prep, me_capability, me_powers_refresh
from hengbot.model import SV_WAND_STONE_TO_MUD, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.stationary_bounds import FINALE_HOLD_MAX_DECISIONS
from tests.support import finale_416
from tests.support.recorded import EDIT, _policy

FIXTURE = "finale-hold-melt-n1e-022-1221.jsonl.gz"
HELD_AT = (12, 87)
LIST_TURN = 6385876
HOLD = angband_finale_battle.HOLD_REASON
BROWSE = "bB"


def _wand_rows(stone_to_mud: int) -> tuple:
    return tuple({"name": me_capability.names("wand", sval)[0], "current": current, "max": count,
                  "charging": 0, "fail": 5, "success": 95}
                 for sval, count, current in ((SV_WAND_STONE_TO_MUD, 60, stone_to_mud), (29, 30, 30)))


def replay(answer: int = 1) -> list:
    """(turn, (y, x), key, reason) of every board, on one policy; ``answer`` is the Stone to Mud
    count each browse of the wand list shows."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the browse's answer list (Stone to Mud ``answer``) on the board after bB
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    raw_boards = finale_416.boards(FIXTURE)
    directory = TemporaryDirectory()
    try:
        policy = _policy(Path(directory.name), monrace)
        first = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw_boards[0]), monrace))
        policy.prime(first)
        policy._me_power_resume_reads = True
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        held = finale_prep.phase(policy)
        held.lifted, held.step = True, finale_prep.DONE
        wand = (LIST_TURN, _wand_rows(0))
        decided, owner, answered = [], None, False
        for raw in raw_boards:
            raw = copy.deepcopy(raw)
            if owner:
                raw["_completed_operation_owner"] = owner
            if answered:
                raw["_magic_eater_power_list"] = {"kind": "wand", "rows": list(_wand_rows(answer))}
            board = policy.with_known_skill_exp(parse_snapshot(raw, monrace))
            lists = finale_416.device_lists(board.turn)
            lists["wand"] = (getattr(policy, "_me_device_lists", None) or {}).get("wand", wand)
            policy._me_device_lists = lists
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            decided.append((board.turn, (board.player.position.y, board.player.position.x), key,
                            policy.last_reason))
            owner = policy.last_reason if key else None
            answered = bool(key) and policy.last_reason == me_powers_refresh.REFRESH_REASON
            if key:
                policy.confirm_key_posted(key)
        return decided
    finally:
        directory.cleanup()


class N1e022FinaleHoldMelt1221RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()
        cls.held = [row for row in cls.rows if row[1] == HELD_AT]

    def test_the_record(self):
        """The recorded stop: the capture's 71 boards (turns 6388596-6388782), all on (12,87)."""
        self.assertEqual(self.rows[-1][1], HELD_AT)
        self.assertEqual(len(self.held), len(self.rows))
        self.assertEqual(len(self.rows), 71)

    def test_the_hold_reads_the_wand_list(self):
        """The first board that would hold for want of a melt browses the wand list instead (no
        game time), and the board after the answer is not a hold."""
        browse = next((index for index, row in enumerate(self.held) if row[2] == BROWSE), None)
        self.assertIsNotNone(browse, self.held[:20])
        self.assertEqual(self.held[browse][3], me_powers_refresh.REFRESH_REASON)
        self.assertNotIn(HOLD, [row[3] for row in self.held[:browse]], self.held[:browse])
        self.assertNotEqual(self.held[browse + 1][3], HOLD, self.held[browse:browse + 5])

    def test_no_hold_reaches_the_bound(self):
        """No run of holds on the cell reaches the stationary bound."""
        run = longest = 0
        for row in self.held:
            run = run + 1 if row[3] == HOLD else (run if row[2] == BROWSE else 0)
            longest = max(longest, run)
        self.assertLess(longest, FINALE_HOLD_MAX_DECISIONS, self.held[:40])


class N1e022FinaleMeltOut1221RecordedTest(unittest.TestCase):
    """DECLARED CONSTRUCTED: every browse's answer shows Stone to Mud at 0 (no charge came back)."""

    @classmethod
    def setUpClass(cls):
        cls.rows = replay(answer=0)

    def test_two_zero_reads_recall(self):
        """Two reads ``MELT_REREAD_GAME_TURNS`` apart that show 0 decide the leave: Word of Recall
        (``melt_out``), before the hold's stationary bound and with no stationary stop."""
        browses = [row for row in self.rows if row[2] == BROWSE]
        self.assertGreaterEqual(len(browses), 2, self.rows[:20])
        self.assertGreaterEqual(browses[1][0] - browses[0][0],
                                angband_finale_battle.MELT_REREAD_GAME_TURNS, browses)
        recall = next((row for row in self.rows
                       if row[3] == angband_finale_battle.RECALL_REASON), None)
        self.assertIsNotNone(recall, self.rows)
        self.assertGreater(recall[0], browses[1][0])
        self.assertFalse([row for row in self.rows if (row[3] or "").startswith("stationary:")])


if __name__ == "__main__":
    unittest.main()
