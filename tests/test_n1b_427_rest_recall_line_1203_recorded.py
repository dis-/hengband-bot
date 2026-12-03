"""n1-b life-427: the committed departure's recall read refused at the stock target, after the
town rest refilled the absorbed *Destruction*.

n1-b life-427 (Klackon Magic-Eater Lv43, build bot-aaf7a44c4) stopped on 2026-12-03 22:34:13
(turn 10755913) on town:blocked:repetition, 11 seconds after coming home from 86F with 9 Word of
Recall scrolls (the stock target 11, its return line 10 at the 90F planned depth); the Temple and
the Alchemist were sold out.  The town end waived the recall top-up at the dive's own line
(policy ``_recall_adequate``: 3 + 1 reads, departure_leaf_classes TOP_UP; the restock wait
answered ``<restock-unwaitable> recall adequate=True``) and committed the departure (cause
top-up-adequate, its label ``repetition``).  The departure rung first refilled the absorbed
*Destruction* (24 of 26) by the counted town rest 'R77' (twice: a town monster cut the first),
then asked the recall read; the town-to-dungeon boundary (policy_navigation
``_dungeon_entry_allowed``) still required the stock target's return line, 9 < 10, the rung
answered the wait '5', and town_blocked_carry halted the bot.  The rest was no part of the
refusal: neither the cycle detector nor any repetition counter fired (the label is the forced
departure's own); before 2026-12-03 the inn's night had passed ~40,000 game turns, and the
suppliers restocked over it.

The fix: the committed departure (``minimum``) passes the boundary at the line its town end
waived the top-up at (``_recall_adequate``), one line instead of two.

Fixture ``n1b-427-rest-recall-line-1203`` (tests/extract_n1b_427_rest_recall_line_1203_fixture.py):
the visit's town-arrival checkpoint and all 15 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import dataclasses
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import me_town_rest
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-427-rest-recall-line-1203"
STOP_STEP = 14
STOP = "town:blocked:repetition"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


def recall_lines(policy, board, depth=90):
    """For 0..12 carried Recall scrolls on the stop's board: the town end's waiver line
    (``_recall_adequate``) and the boundary's answer to the committed departure (``minimum``)
    and to an ordinary one.  The boundary's other checks are the board's own."""
    scroll = next(item for item in board.inventory if item.is_recall_scroll)
    rest = [item for item in board.inventory if item is not scroll]
    lines = {}
    for count in range(13):
        carried = rest + ([dataclasses.replace(scroll, count=count)] if count else [])
        shaped = dataclasses.replace(board, inventory=carried)
        lines[count] = (
            policy._recall_adequate(shaped, depth),
            policy._dungeon_entry_allowed(
                shaped, via_recall=True, destination_depth=depth, minimum=True),
            policy._dungeon_entry_allowed(
                shaped, via_recall=True, destination_depth=depth, minimum=False),
        )
    return lines


class RestRecallLine427Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index == STOP_STEP:
                    cls.ledger = policy._supply_ledger(board, 90)["recall"]
                    cls.adequate = policy._recall_adequate(board, 90)
                    cls.lines = recall_lines(policy, board)
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, key, policy.last_reason))
                post(policy, recorded["key"])

    def test_the_recording_is_the_stop(self):
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)
        self.assertIsNone(self.recorded[STOP_STEP]["key"])
        rests = [row["key"] for row in self.recorded if row["reason"] == me_town_rest.REST_REASON]
        self.assertEqual(rests, ["R77\r", "R77\r"])
        self.assertEqual((self.ledger.count, self.ledger.required_return), (9, 10))
        self.assertFalse(self.ledger.obtainable)
        self.assertTrue(self.adequate)

    def test_the_visit_replays_as_live_up_to_the_stop(self):
        for (index, key, reason), recorded in zip(self.rows[:STOP_STEP], self.recorded):
            self.assertEqual((key, reason), (recorded["key"], recorded["reason"]), index)

    def test_the_committed_departure_reads_the_recall(self):
        _index, key, reason = self.rows[STOP_STEP]
        self.assertEqual(reason, "town:repetition-depart:recall")
        self.assertTrue(key.startswith("r"), key)

    def test_one_recall_line_for_the_committed_departure(self):
        # The class, not the one count: whatever the town end waived the top-up at, the boundary
        # lets the committed departure through, and nothing below that line; an ordinary
        # departure still wants the stock target's return line (10 at 90F).
        for count, (adequate, committed, ordinary) in self.lines.items():
            self.assertEqual(committed, adequate or ordinary, count)
            self.assertEqual(ordinary, count >= 10, count)
        self.assertTrue(any(adequate and not ordinary
                            for adequate, _committed, ordinary in self.lines.values()))


if __name__ == "__main__":
    unittest.main()
