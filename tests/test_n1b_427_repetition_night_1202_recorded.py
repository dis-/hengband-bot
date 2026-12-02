"""The repetition remedy's Recall to a 50F+ dive takes the inn's night first while the absorbed
*Destruction* is short (policy_town's repetition rung reads me_inn_refill ``destruction_key``,
the same answer as the ordinary read point; 2026-12-02).

n1-b life-427 (Magic-Eater Lv35, HP 539, build bot-825a13bcc) stopped on 2026-12-02 23:14:05 under
``town:blocked:destruction-means-spent-loop``: the two dives before (23:12:14 and 23:13:26) left
town by ``town:repetition-depart:recall`` with the departure leaf ``destruction_staff_settled``
failed, the town's 50F+ gate counting the absorbed *Destruction* at the count the inn gives back
(me_capability, me_inn_refill ``refill_open``) though no night was taken, and both 58F arrivals
read the means-spent Recall on their first board.  Resumed, it read 5 more such Recalls between
23:23:14 and 23:24:37 (14 between 22:38 and 23:13).

Recorded: tests/fixtures/n1b-427-repetition-night-1202
(tests/extract_n1b_427_repetition_night_1202_fixture.py), the town board of 23:23:29 (turn
5500944) where live read ``town:repetition-depart:recall`` 'rfa'.

DECLARED CONSTRUCTED:
* the board is decided by a fresh production policy primed with it; the town's repetition block
  (``_town_blocked_reason`` "repetition", a retained latch of the live visit), the committed
  departure and a current Home catalogue are set as live had them; the first decision's Home scan
  is posted and the board decided again;
* the absorbed-power lists are n1-c life-228's (fixture n1c-228-tour-passed-1202) with the
  absorbed *Destruction* at 0 of 5 charges (n1-b's own lists were not captured);
* the revert: the repetition rung without the night (me_inn_refill ``destruction_key`` patched
  to answer None there only).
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

from hengbot import me_inn_refill, me_town_rest
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
DIRECTORY = FIXTURES / "n1b-427-repetition-night-1202"
LISTS = FIXTURES / "n1c-228-tour-passed-1202" / "me-device-lists.json.xz"
DESTRUCTION = "*破壊*"


def _xz(path):
    return lzma.decompress(path.read_bytes()).decode("utf-8")


def no_night_on_repetition():
    """The rung before this change: the repetition rung asked no night (the ordinary read point
    still does: its call is told apart by the policy's repetition block)."""
    original = me_inn_refill.destruction_key

    def destruction_key(policy, snapshot):
        if policy._town_blocked_reason == "repetition":
            return None
        return original(policy, snapshot)
    return mock.patch.object(me_inn_refill, "destruction_key", destruction_key)


class N1b427RepetitionNight1202RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.board = json.loads(_xz(DIRECTORY / "board.json.xz"))
        cls.live = json.loads(_xz(DIRECTORY / "live-decision.json.xz"))
        lists = json.loads(_xz(LISTS))
        for row in lists["staff"][1]:
            if row["name"] == DESTRUCTION:
                row["current"], row["max"] = 0, 5
        cls.lists = lists

    def decide(self, *, revert=()):
        """[(reason, key)] of three decisions of the recorded board."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.board), self.monrace)
            policy.prime(start)
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
            decided = []
            for _ in range(3):
                policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
                policy._town_blocked_reason = "repetition"
                policy._visit_departure_committed = True
                policy._home_knowledge_current = True
                policy._home_scan_complete = True
                board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(self.board), self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided.append((policy.last_reason, key))
                if key:
                    policy.confirm_key_posted(key)
            return decided

    def test_the_record(self):
        self.assertEqual(self.live, [5500944, "town:repetition-depart:recall", "rfa"])
        self.assertEqual(self.board["floor"]["level"], 0)

    def test_the_repetition_takes_the_night(self):
        reasons = [reason for reason, _key in self.decide()]
        # The refill destruction_key answers: the counted rest in town before the inn's night
        # since supervisor 2026-12-03 (me_town_rest), the night when the rest does not answer.
        self.assertTrue({me_inn_refill.DESTRUCTION_APPROACH_REASON, me_town_rest.REST_REASON} & set(reasons),
                        reasons)
        self.assertNotIn("town:repetition-depart:recall", reasons)

    def test_revert_reads_recall_as_live(self):
        decided = self.decide(revert=(no_night_on_repetition(),))
        self.assertIn(("town:repetition-depart:recall", "rfa"), decided)


if __name__ == "__main__":
    unittest.main()
