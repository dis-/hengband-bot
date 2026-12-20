"""The Home-full relief identifies only a ware whose identification need can be met now (2026-12-20).

n1-a life-550 (Amberite Chaos Warrior Lv46) stopped at 2026-12-20 01:02:46 on
town:blocked:stage-deadline:home.  The Home was full (240 of 240); the relief (policy_home
``_home_full_relief_key``) picked the carried known egos to identify ((聖戦者)カタナ, オログの危ない
水着, オログの防護服, ...): its choice asked only for a normal identification source (the carried
Identify staffs), while a known ware not fully known needs *Identify* (``_carried_identify_command``'s
``full=target.known``), which nothing carried.  Each was then skipped
(home:full-skip:identification-source-unavailable, 17 times in the visit) and the visit spent the
home stage's deadline.

Supervisor 2026-12-20 (n1a-550-home-relief-1220): one answer to "can this item's identification
need be met now" (policy ``_identification_need_met_now``: normal for an unknown item, *Identify*
for a known one), read by the relief's choice and by its execution's own source question; a ware
it does not meet is not chosen, and with none the relief waits for a source as before.

Recorded (tests/extract_n1a_550_home_relief_ident_1220_fixture.py,
``n1a-550-home-relief-ident-1220``): the visit's town-arrival checkpoint and its first 12 journal
rows, replayed through the public ``choose_key`` (each row posts the recorded key, so the boards
stay the live ones).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-home-relief-ident-1220"
SKIP = "home:full-skip:identification-source-unavailable"
SKIP_ROWS = (7, 8, 9, 10)
KATANA = "(聖戦者)カタナ (3d4) (+10,+16) [+1] (+4)"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class HomeReliefIdent1220RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.policy, _journal, steps = load(FIXTURE, Path(scratch.name))
        cls.rows = []
        cls.boards = []
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = cls.policy.choose_key(board)
            cls.rows.append((index, recorded["key"], recorded["reason"], key, cls.policy.last_reason))
            cls.boards.append(board)
            post(cls.policy, recorded["key"])

    def test_record(self):
        recorded = {index: reason for index, _key, reason, _new, _new_reason in self.rows}
        for index in SKIP_ROWS:
            self.assertTrue(recorded[index].endswith(SKIP), (index, recorded[index]))
        board = self.boards[SKIP_ROWS[0]]
        katana = next(item for item in board.inventory if item.name.startswith(KATANA))
        self.assertTrue(katana.known and not katana.fully_known)
        # A normal source is carried (the Identify staffs), *Identify* is not.
        self.assertIsNotNone(self.policy._carried_identification_source(board, full=False))
        self.assertIsNone(self.policy._carried_identification_source(board, full=True))
        self.assertFalse(self.policy._identification_need_met_now(board, katana))

    def test_no_ware_is_chosen_to_be_skipped_for_want_of_identify(self):
        # Before: rows 7-10 decided the four skips, as live.
        for index, _key, _reason, key, reason in self.rows:
            with self.subTest(row=index):
                self.assertFalse(str(reason).endswith(SKIP), (key, reason))


if __name__ == "__main__":
    unittest.main()
