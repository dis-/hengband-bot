"""After the inn's night the absorbed-power lists are read again at the head of the next decision,
before the recall to the dive (me_inn_refill ``observe`` marks them stale, me_device_attacks
``mark_stale``; me_powers_refresh ``resume_read_key`` reads them; 2026-12-02).

n1-b life-427 (Magic-Eater Lv35, HP 539, build bot-825a13bcc), 2026-12-02 23:22:19 - 23:22:35:
the night before the recall to a 50F+ dive was taken (depart:inn-refill:destruction:rest, turn
5402830), the board after it asked the spectator's periodic refresh, which waits for a safe
filler; the town's next keys were a store walk and the recall read, so no list was shown again.
The 54F arrival (turn 5450621) read the absorbed *Destruction* from the list shown before the
night (spent) and read the means-spent Recall on its first board.

Recorded: tests/fixtures/n1b-427-night-lists-1202 (tests/extract_n1b_427_night_lists_1202_fixture.py),
the 4 town boards from the board after the night (5450008) to the recall read (5450271).

DECLARED CONSTRUCTED:
* a fresh production policy primed with the first board, the night recorded as posted on turn
  5402830 (me_inn_refill ``REFRESH_AFTER``, what the stay's key sets), the process's list reads
  on (``_me_power_resume_reads``, set by the CLI for every live process);
* the absorbed-power lists are n1-c life-228's (fixture n1c-228-tour-passed-1202) with the
  absorbed *Destruction* at 0 of 5 charges (n1-b's own lists were not captured);
* the revert: ``observe`` asking the periodic refresh as before this change.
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

from hengbot import me_device_attacks, me_inn_refill, me_powers_refresh
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
DIRECTORY = FIXTURES / "n1b-427-night-lists-1202"
LISTS = FIXTURES / "n1c-228-tour-passed-1202" / "me-device-lists.json.xz"
NIGHT = 5402830
DESTRUCTION = "*破壊*"


def _xz(path):
    return lzma.decompress(path.read_bytes()).decode("utf-8")


def periodic_refresh():
    """``observe`` before this change: the night asks the spectator's periodic refresh."""
    return mock.patch.object(me_device_attacks, "mark_stale",
                             lambda policy, kinds: me_powers_refresh.request_refresh(policy))


class N1b427NightLists1202RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz(DIRECTORY / "boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz(DIRECTORY / "live-decisions.json.xz"))
        lists = json.loads(_xz(LISTS))
        for row in lists["staff"][1]:
            if row["name"] == DESTRUCTION:
                row["current"], row["max"] = 0, 5
        cls.lists = lists

    def replay(self, *, revert=()):
        """[(turn, reason, key)] of every board, each completed with the live key."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        decided = []
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
            policy._me_power_resume_reads = True
            setattr(policy, me_inn_refill.REFRESH_AFTER, NIGHT)
            for raw, (_turn, _reason, live_key) in zip(self.boards, self.live):
                policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
                board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided.append((board.turn, policy.last_reason, key))
                if live_key:
                    policy.confirm_key_posted(live_key)
        return decided

    def test_the_record(self):
        self.assertEqual([row[1] for row in self.live],
                         ["shop:travel", "shop:observe-and-leave", "town:recall-to-angband",
                          "town:wait-recall-step-off"])

    def test_the_lists_are_read_before_the_recall(self):
        decided = self.replay()
        browsed = [row for row in decided if row[1] == me_powers_refresh.REFRESH_REASON]
        self.assertTrue(browsed, decided)
        self.assertTrue(all((key or "").startswith("b") for _turn, _reason, key in browsed))
        # The first board after the night already reads a list.
        self.assertEqual(decided[0][1], me_powers_refresh.REFRESH_REASON)

    def test_revert_reads_no_list(self):
        decided = self.replay(revert=(periodic_refresh(),))
        self.assertNotIn(me_powers_refresh.REFRESH_REASON, [row[1] for row in decided])


if __name__ == "__main__":
    unittest.main()
