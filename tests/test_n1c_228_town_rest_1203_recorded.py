"""Before a 50F+ dive the absorbed *Destruction*'s shortfall is refilled by a counted rest in town,
not by the inn's night (me_town_rest, me_inn_refill ``destruction_key``; supervisor decision
2026-12-03).

n1-c life-228 (zombie Magic-Eater Lv50, HP 1028, build 6680a7f3a), 2026-12-03 06:34:01 (turn
39062906): the night before the recall to the dive was taken (``depart:inn-refill:destruction:rest``
'3r<ESC>'); the board after it was turn 39100002, 37,096 game turns later, and a second night
followed 50 seconds after (turn 39100871 -> 39150511, 49,640 game turns).  27 such nights in
3.08 hours, 40,075 game turns each on average, 77% of the game time of 03:06-06:10.

Recorded: tests/fixtures/n1c-228-town-rest-1203 (tests/extract_n1c_228_town_rest_1203_fixture.py),
the board of the night and the live rows of the two nights.

DECLARED CONSTRUCTED:
* the board is decided by a fresh production policy primed with it; the visit's departure is
  reached through the town's repetition rung (``_town_blocked_reason`` "repetition", the committed
  departure, a current Home catalogue), the other read point of ``destruction_key`` (the ordinary
  one is reached only after the whole visit's shopping, which a fresh policy does not replay);
* the absorbed-power lists are an earlier checkpoint's of the same life (fixture
  n1c-228-tour-passed-1202, turn 31621372: *Destruction* 39 of 42); the lists after the rest are
  the same with the *Destruction* full;
* the process's list reads on (``_me_power_resume_reads``, set by the CLI for every live process);
* the board after the rest is the night's board with the turn moved on by the rest;
* the revert: ``me_town_rest.key`` answering None (the inn's night only, before this change).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import me_device_attacks, me_inn_refill, me_powers_refresh, me_town_rest, town_visit_plan
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
DIRECTORY = FIXTURES / "n1c-228-town-rest-1203"
LISTS = FIXTURES / "n1c-228-tour-passed-1202" / "me-device-lists.json.xz"
DESTRUCTION = "*破壊*"
NIGHT = 39062906
# The rest's game turns on the board after it (R<n> at the board's speed, ample).
RESTED = 1000


def _xz(path):
    return lzma.decompress(path.read_bytes()).decode("utf-8")


def inn_only():
    """Before this change: no rest, the inn's night answers the shortfall."""
    return mock.patch.object(me_town_rest, "key", lambda *args, **kwargs: None)


class N1c228TownRest1203RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.board = json.loads(_xz(DIRECTORY / "board.json.xz"))
        cls.live = json.loads(_xz(DIRECTORY / "live-nights.json.xz"))
        cls.lists = json.loads(_xz(LISTS))

    def _lists(self, turn, *, full=False):
        lists = copy.deepcopy(self.lists)
        for row in lists["staff"][1]:
            if row["name"] == DESTRUCTION and full:
                row["current"] = row["max"]
        return {kind: (turn, tuple(rows)) for kind, (_turn, rows) in lists.items()}

    def decide(self, *, revert=(), after=False):
        """[(turn, reason, key)]: three decisions of the night's board, then (``after``) three of
        the board after the first rest, the lists refilled once the refresh is asked."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        decided = []
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.board), self.monrace)
            policy.prime(start)
            policy._me_device_lists = self._lists(start.turn)
            policy._me_power_resume_reads = True
            boards = [self.board] * 3
            if after:
                later = copy.deepcopy(self.board)
                later["turn"] = self.board["turn"] + RESTED
                boards += [later] * 3
            for raw in boards:
                policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
                policy._town_blocked_reason = "repetition"
                policy._visit_departure_committed = True
                policy._home_knowledge_current = True
                policy._home_scan_complete = True
                board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided.append((board.turn, policy.last_reason, key))
                if policy.last_reason == me_powers_refresh.REFRESH_REASON:
                    # The list read shows the refilled *Destruction* (DECLARED CONSTRUCTED).
                    policy._me_device_lists = self._lists(board.turn, full=True)
                    setattr(policy, me_device_attacks.STALE, frozenset())
                if key:
                    policy.confirm_key_posted(key)
            return decided

    def test_the_record(self):
        self.assertEqual(self.live[1], [NIGHT, me_inn_refill.DESTRUCTION_REST_REASON, "3r\x1b"])
        self.assertEqual(self.live[3][1], me_inn_refill.DESTRUCTION_REST_REASON)
        self.assertEqual(self.board["turn"], NIGHT)
        self.assertEqual(self.board["floor"]["level"], 0)

    def test_the_shortfall_is_rested(self):
        decided = self.decide()
        rests = [key for _turn, reason, key in decided if reason == me_town_rest.REST_REASON]
        self.assertTrue(rests, decided)
        self.assertTrue(all(re.fullmatch(r"R[1-9][0-9]*\r", key) for key in rests), rests)
        # 3 uses of 42 at life-228's INT and Regeneration: 20 world ticks, well under a night.
        self.assertLess(int(rests[0][1:-1]), 100)
        self.assertNotIn(me_inn_refill.DESTRUCTION_REST_REASON, [row[1] for row in decided])
        self.assertNotIn(me_inn_refill.DESTRUCTION_APPROACH_REASON, [row[1] for row in decided])

    def test_the_lists_are_read_after_the_rest_and_the_dive_goes_on(self):
        decided = self.decide(after=True)
        later = [row for row in decided if row[0] == NIGHT + RESTED]
        self.assertEqual(later[0][1], me_powers_refresh.REFRESH_REASON, decided)
        reasons = [row[1] for row in later]
        self.assertNotIn(me_town_rest.REST_REASON, reasons)
        self.assertNotIn(me_inn_refill.DESTRUCTION_REST_REASON, reasons)
        self.assertNotIn(me_inn_refill.DESTRUCTION_APPROACH_REASON, reasons)

    def test_the_rest_is_no_stage_deadline_operation(self):
        board = parse_snapshot(copy.deepcopy(self.board), self.monrace)
        self.assertTrue(town_visit_plan.is_game_wait(board, me_town_rest.REST_REASON))

    def test_revert_takes_the_night_as_live(self):
        decided = self.decide(revert=(inn_only(),))
        self.assertIn((NIGHT, me_inn_refill.DESTRUCTION_REST_REASON, "3r\x1b"), decided)
        self.assertNotIn(me_town_rest.REST_REASON, [row[1] for row in decided])


if __name__ == "__main__":
    unittest.main()
