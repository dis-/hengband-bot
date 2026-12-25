"""Quest 25 on n1-d life-023 (2026-12-25 18:56:17-18:56:54): the restock's leave, and its record.

The attempt (Zombie Magic-Eater CL40, max HP 936) entered with TEN Healing potions, not the budget's
five: eight were drunk before the read, each under the plan's own heal line (0.70 of the maximum HP,
QUEST_25 ``heal_threshold_ratio``), and the ninth after it (``DRINKS``).  The budget's floor (2)
was reached in the sweep, the ninth phase (read in every phase since supervisor 2026-12-10 S4), on the drink at HP 652/958 and Word of Recall was read on the next board at HP 941/958: the
"high HP" of the leave is the drink itself.  Nothing the attempt left behind said so (the decision
log had rotated): quest-attempts.jsonl held ``failed`` and ``left`` alone.

The row (supervisor 2026-12-25, quest_attempt_ledger ``note_leave_read``): written once, when the board
after the read shows Recall active.

Recorded: tests/fixtures/n1d-023-q25-restock-row-1225.json.gz
(tests/extract_n1d_023_q25_restock_row_1225_fixture.py): the eight boards of turns 2605570-2605604 and
the keys sent.  A fresh policy (tests/test_n1b_382_q25_patrol_owner_1113_recorded ``new_policy``)
restores the phase battle's record and decides them through the public ``choose_key``, each recorded
key confirmed as posted.

DECLARED PARTIAL STATE: the skill knowledge is n1-c life-223's (tests/fixtures/
n1c-223-q25-restock-1127.json.gz), the absorbed lists those of 18:05 the same day, the battle record a
replay's of the attempt's earlier boards (the extraction tool's docstring), and the count the floor
was entered with is set to the first recorded board's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import ConservativePolicy  # noqa: F401 -- first: the plan modules import in a cycle alone
from hengbot import quest_attempt_ledger, quest_entry_supply
from hengbot.model import parse_snapshot
from tests import test_n1b_382_q25_patrol_owner_1113_recorded as replay

_FIXTURES = Path(__file__).with_name("fixtures")
with gzip.open(_FIXTURES / "n1d-023-q25-restock-row-1225.json.gz", "rt", encoding="utf-8") as _stream:
    CASE = json.load(_stream)
with gzip.open(_FIXTURES / "n1c-223-q25-restock-1127.json.gz", "rt", encoding="utf-8") as _stream:
    SKILL = json.load(_stream)["skill"]   # DECLARED PARTIAL STATE (module note)

FLOOR = (0, 48, 25)
HEAL_BOARD, READ_BOARD, ACTIVE_BOARD = 2605589, 2605596, 2605599
RESTOCK = "quest25:restock-recall"


def drive(until: int):
    """({turn: (key, reason)}, the ledger's rows) of the recorded boards through turn ``until``."""
    answers = {}
    with TemporaryDirectory() as raw:
        directory = Path(raw)
        policy = replay.new_policy(directory, copy.deepcopy(CASE["device_lists"]), None, dict(CASE, skill=SKILL))
        path = policy._quest_outcome_ledger_path = directory / quest_attempt_ledger.FILE_NAME
        setattr(policy, quest_entry_supply.STATE,
                (FLOOR, {quest_entry_supply.HEALING: CASE["entry"]["healing"]}))
        for board, key in zip(CASE["second"]["boards"], CASE["keys"]):
            decided = policy.choose_key(parse_snapshot(copy.deepcopy(board), policy._monrace_knowledge))
            answers[board["turn"]] = (decided, policy.last_reason)
            policy.confirm_key_posted(key)
            if board["turn"] == until:
                break
        rows = ([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                if path.exists() else [])
    return answers, rows


class TheRecordingTest(unittest.TestCase):

    def test_ten_potions_entered_and_eight_were_drunk_under_the_heal_line(self):
        self.assertEqual(CASE["entry"], {"turn": 2600472, "healing": 10})
        drinks = CASE["drinks"]
        self.assertEqual([(row["before"], row["after"]) for row in drinks], [(n, n - 1) for n in range(10, 1, -1)])
        self.assertEqual(sum(row["turn"] < READ_BOARD for row in drinks), 8)
        self.assertTrue(all(row["key"].startswith("q") and row["hp"] / row["max_hp"] < 0.70 for row in drinks))
        self.assertEqual(dict(zip((board["turn"] for board in CASE["second"]["boards"]), CASE["keys"]))[READ_BOARD],
                         "rm")


class TheLeaveRowTest(unittest.TestCase):

    def test_the_drink_then_the_read_and_one_row_saying_why(self):
        answers, rows = drive(CASE["second"]["boards"][-1]["turn"])
        self.assertEqual(answers[HEAL_BOARD][1], "quest-strategy:heal")
        self.assertTrue(answers[HEAL_BOARD][0].startswith("q"), answers[HEAL_BOARD])
        self.assertEqual(answers[READ_BOARD], ("rm", RESTOCK))
        self.assertEqual([row["event"] for row in rows], ["restock-recall"])
        self.assertEqual({name: rows[0][name] for name in (
            "quest", "turn", "hp", "max_hp", "arms", "phase", "healing_entry", "healing")}, {
            "quest": 25, "turn": READ_BOARD, "hp": 941, "max_hp": 958, "arms": ["healing"],
            "phase": "sweep","healing_entry": 10, "healing": 2})
        self.assertIn("lookouts", rows[0])

    def test_a_read_not_proven_leaves_no_row(self):
        answers, rows = drive(READ_BOARD)
        self.assertEqual(answers[READ_BOARD][1], RESTOCK)
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
