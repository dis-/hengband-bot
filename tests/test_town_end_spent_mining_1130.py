"""Only a MECHANISM leaf stops the town end; a non-mandatory need the mining cannot answer departs
(owner 2026-11-30, MAINTAINABILITY.md rule 2, the 2026-11-30 maintainability review's L4).

Owner 2026-11-30, question "when a non-mandatory provision (identify staff, spare food etc.) cannot
be bought and 1F mining cannot be used, what to do?", answer 「採掘をもう1回許す」: one more 1F
mining run in the same stay to raise funds; if still short, depart and retry at the next visit.
Mandatory conditions stay as they were.

DECLARED CONSTRUCTED: every material here is built by hand (town_terminal ``TownEndMaterial``);
the leaves are the classification table's own (departure_leaf_classes ``CLASSES``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import dataclasses
import unittest
from types import SimpleNamespace
from unittest import mock

from hengbot import departure_leaf_classes, town_end_mining
from hengbot.town_terminal import TownEndMaterial, verdict_town_end

NON_MECHANISM = sorted(leaf for name, leaves in departure_leaf_classes.CLASSES.items()
                       if name != "mechanism" for leaf in leaves)
EPOCH = 7800811


def material(leaf, *, departs, startable=False, set_open=False, runs_spent=False,
             rescues_spent=True, gap=False):
    return TownEndMaterial(
        unmet=(leaf,), survival_unmet=(), mining_set_open=set_open, mining_startable=startable,
        purchase_gaps=(leaf,) if gap else (), departs_when_spent=(leaf,) if departs else (),
        mining_runs_spent=runs_spent, rescues_spent=rescues_spent)


def departs(leaf, *, adequate):
    """The leaf's own ``departs_when_spent`` answer, its TOP_UP adequacy fixed to ``adequate``."""
    lines = {name: (lambda *_: adequate) for name in departure_leaf_classes.TOP_UP}
    with mock.patch.dict(departure_leaf_classes.TOP_UP, lines):
        return leaf in departure_leaf_classes.departs_when_spent(None, None, (leaf,))


class SpentMiningVerdictTest(unittest.TestCase):
    def test_no_non_mandatory_leaf_stops_without_rescue_or_mining(self):
        # L4: every non-MECHANISM leaf the owner's decision covers -- OPTIONAL, a TOP_UP at its
        # line, a PROVISIONS leaf below it -- departs once nothing answers it.
        covered = 0
        for leaf in NON_MECHANISM:
            for adequate in (True, False):
                if not departs(leaf, adequate=adequate):
                    continue
                covered += 1
                for startable, set_open, runs_spent in ((False, False, False),
                                                       (True, True, False),
                                                       (True, False, True)):
                    with self.subTest(leaf=leaf, adequate=adequate, startable=startable,
                                      set_open=set_open, runs_spent=runs_spent):
                        end = verdict_town_end(material(
                            leaf, departs=True, startable=startable, set_open=set_open,
                            runs_spent=runs_spent))
                        self.assertEqual(end, ("waive", (leaf,)))
        self.assertGreaterEqual(covered, len(departure_leaf_classes.OPTIONAL)
                                + len(departure_leaf_classes.TOP_UP))

    def test_no_non_mechanism_leaf_stops_while_mining_can_start(self):
        for leaf in NON_MECHANISM:
            for departs_ in (True, False):
                with self.subTest(leaf=leaf, departs=departs_):
                    end = verdict_town_end(material(leaf, departs=departs_, startable=True))
                    self.assertEqual(end, ("mine", (leaf,)))

    def test_the_rescues_answer_first(self):
        for leaf in NON_MECHANISM:
            with self.subTest(leaf=leaf):
                end = verdict_town_end(material(leaf, departs=True, rescues_spent=False))
                self.assertEqual(end.kind, "rescue")

    def test_the_stay_mines_one_more_run_then_departs(self):
        # The 2026-11-02 cycle and one more run: a purchase gap mines at once until the stay's
        # runs are spent, then the rescues and the waiver answer.
        leaf = "identify_staff_ready"
        self.assertEqual(town_end_mining.TOWN_END_MINING_RUNS, 2)
        self.assertEqual(verdict_town_end(material(leaf, departs=True, startable=True, gap=True,
                                                   rescues_spent=False)).kind, "mine")
        self.assertEqual(verdict_town_end(material(leaf, departs=True, startable=True, gap=True,
                                                   runs_spent=True, rescues_spent=False)).kind,
                         "rescue")
        self.assertEqual(verdict_town_end(material(leaf, departs=True, startable=True, gap=True,
                                                   runs_spent=True)).kind, "waive")

    def test_mandatory_leaves_keep_their_path(self):
        # Owner 2026-11-30: the mandatory conditions stay as they were -- the mining cycle with no
        # cap, else the named stop.
        for leaf in sorted(departure_leaf_classes.MUST_HAVE):
            with self.subTest(leaf=leaf):
                self.assertFalse(departs(leaf, adequate=False))
                self.assertEqual(verdict_town_end(material(
                    leaf, departs=False, startable=True, runs_spent=True)).kind, "mine")
                self.assertEqual(verdict_town_end(material(leaf, departs=False)),
                                 ("stop", (leaf,)))

    def test_a_mechanism_leaf_stops(self):
        for leaf in sorted(departure_leaf_classes.MECHANISM):
            with self.subTest(leaf=leaf):
                end = verdict_town_end(material(leaf, departs=True, startable=True,
                                                rescues_spent=False))
                self.assertEqual(end, ("stop", (leaf,)))

    def test_the_visit_waiver_holds_for_this_visit_only(self):
        policy = SimpleNamespace(_town_visit_epoch=EPOCH)
        departure_leaf_classes.waive_for_visit(policy, ("identify_staff_ready", "food_ready"))
        self.assertEqual(departure_leaf_classes.waived_for_visit(policy),
                         frozenset({"identify_staff_ready"}))
        below = {"identify_staff_ready": lambda *_: False}
        with mock.patch.dict(departure_leaf_classes.TOP_UP, below):
            self.assertEqual(departure_leaf_classes.adequate_top_ups(
                policy, None, ("identify_staff_ready",)), ("identify_staff_ready",))
            policy._town_visit_epoch = EPOCH + 1
            self.assertEqual(departure_leaf_classes.adequate_top_ups(
                policy, None, ("identify_staff_ready",)), ())

    def test_the_stays_runs_count_from_its_returns(self):
        record = town_end_mining.TownEndMiningCycle(
            unmet=("identify_staff_ready",), cycles=1, started_turn=0,
            stage=town_end_mining.STAGE_RETURNED, chain=1)
        policy = SimpleNamespace(_town_end_mining_cycle=record)
        self.assertFalse(town_end_mining.runs_spent(policy))
        policy._town_end_mining_cycle = dataclasses.replace(record, chain=2)
        self.assertTrue(town_end_mining.runs_spent(policy))
        policy._town_end_mining_cycle = dataclasses.replace(
            record, chain=2, stage=town_end_mining.STAGE_DEPARTED)
        self.assertFalse(town_end_mining.runs_spent(policy))


if __name__ == "__main__":
    unittest.main()
