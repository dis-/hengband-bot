"""A departure refused by the swap its own question planned is answered by that swap's rescue, not
stopped on a waived leaf (n1-a life-550, 2026-12-26 22:44:45, build bot-adb6861da,
town:blocked:unmet:identify_staff_ready).

Lv50, 1,036,889 gold, pack 20 of 23 with one Identify staff of 19 charges (the target is 20, the
departure needs 5); every leaf unmet at the town end was one the visit may leave without.  The town
end released the identification wait, which lifted the closure of the visit's swap; the forced
departure's own question planned the swap again (one action: the spare ドラゴン・グローブ to the
Home), so its minimum refused ``equipment_transfer_clear``, and the visit stopped on the first leaf
of the end read before all this.

1. The recorded visit: rows 0-27 replay with the recorded keys and reasons.  The loadout worker's
   answer file is put in place before row 8, where the live worker wrote it (22:44:28.896).
2. The stop's board: the swap is served (the walk to the Home) and the departure may be asked again.
3. The visit from there, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only): the gloves go Home and the visit's departure is committed.
   The return leg to the base town by the inn (``fixedquest:q2-teleport``) is not simulated.
4. Without a rescue the stop names the leaf that refused the departure.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hengbot import departure_leaf_classes, town_terminal
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-identify-staff-unmet-2244"
STOP = "town:blocked:unmet:identify_staff_ready"
STOP_ROW = 28
WORKER_ANSWER_ROW = 8
GLOVES = "ドラゴン・グローブ [4,+16]"
LIMIT = 15


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


def arrive(case):
    """(policy, journal, the stop's board, driver, scratch, the rows that differ from the journal)."""
    holder = TemporaryDirectory()
    case.addClassCleanup(holder.cleanup)
    scratch = Path(holder.name)
    driver = cli_driver(scratch)
    policy, journal, steps = load(FIXTURE, scratch, driver=driver)
    differ = []
    for index, (row, supply) in enumerate(steps[:STOP_ROW]):
        if index == WORKER_ANSWER_ROW:
            Path(policy._best_case_gear_path).write_bytes((FIXTURE / "best-case-gear.json").read_bytes())
        board = supply()
        key = driver(policy, board, quiet(policy.choose_key, board))
        if (key, policy.last_reason) != (row["key"], row["reason"]):
            differ.append((index, row["key"], row["reason"], key, policy.last_reason))
        post(policy, row["key"])
    return policy, journal, steps[STOP_ROW][1], driver, scratch, differ


class ServedSwapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.journal, supply, driver, scratch, cls.differ = arrive(cls)
        policy = cls.policy
        cls.before = policy._equipment_transaction_session
        answer = [entry for row in cls.journal for entry in map(json.loads, row["inputs"])
                  if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
        visit = cls.visit = TownVisit(
            policy, json.loads(cls.journal[STOP_ROW]["line"]),
            pages=json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes())),
            shelf=answer["knowledge"]["items"], home_answer=answer, driver=driver, scratch=scratch)
        # The inn's leg back to the base town is not simulated (DECLARED CONSTRUCTED).
        policy._fixed_quest_key = lambda *_args: None
        visit.run(1)
        cls.first = visit.rows[0]
        cls.board = visit.board
        cls.session = policy._equipment_transaction_session
        cls.recorded_causes = set(policy._visit_departure_recorded)
        for _ in range(LIMIT):
            if policy._visit_departure_committed:
                break
            visit.run(1)

    def test_recorded_rows_replay(self):
        self.assertEqual(self.differ, [])
        self.assertEqual(self.journal[STOP_ROW]["reason"], STOP)
        self.assertIsNone(self.before)

    def test_the_planned_swap_is_served(self):
        self.assertEqual(self.first[1], "equipment-transaction:travel-home")
        self.assertEqual([action.kind for action in self.session.plan.actions], ["deposit"])
        self.assertEqual(self.recorded_causes, set())

    def test_the_visit_departs_with_its_one_staff(self):
        self.assertEqual([event for event in self.visit.events if event[0] != "rest"],
                         [("deposit", GLOVES, 1)])
        self.assertEqual(self.policy._visit_departure_committed, town_terminal.TOP_UP_ADEQUATE_CAUSE)
        self.assertFalse([row for row in self.visit.rows if "town:blocked" in row[1]])
        self.assertEqual([item.charges for item in
                          self.policy._carried_identify_staves(self.visit.board)], [19])


class NamedRefusalTest(unittest.TestCase):
    # DECLARED CONSTRUCTED: the recorded stop with no rescue answering.
    def test_the_stop_names_the_refusing_leaf(self):
        policy, _journal, supply, _driver, _scratch, _differ = arrive(type(self))
        board = supply()
        with patch.object(town_terminal, "rescue_key", lambda *_args: None):
            quiet(policy.choose_key, board)
        self.assertEqual(policy.last_reason, "town:blocked:survival:equipment_transfer_clear")
        self.assertIn("identify_staff_ready", departure_leaf_classes.waived_for_visit(policy))


if __name__ == "__main__":
    unittest.main()
