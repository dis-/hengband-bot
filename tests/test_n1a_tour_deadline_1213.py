"""A multi-town errand that reaches a new town on every leg does not spend the buy stage's
deadline (n1-a life-546, 2026-12-13 22:09:41, town:blocked:stage-deadline:buy).

Recorded (tests/extract_n1a_tour_deadline_1213_fixture.py, ``n1a-tour-deadline-1213``): the
whole town visit of the stop capture, decisions 3082-3158 (build bot-357b4a89a).  From 3118 the
cross-town shopping circuit for ``identification-source:full`` takes the inn to towns 0, 1 and
3; in each it looks at the Alchemist and the Armoury (``shop:observe-and-leave``) and in 0 and 1
waits for the Alchemist's restock (``town:wait-restock:alchemist`` R300 x2), buying nothing.
From 3148 the Black Market tour (armed, origin 3, why "gold") takes the inn to towns 0 and 1.
The buy stage's count (town_visit_plan, 2 x 9 = 18, walks not counted) only grew across the
five towns, because an inn fare's new gold follows a travel decision, not a buy one: at 3158,
leaving town 1's Black Market, the visit stopped.

The capture holds no town-arrival checkpoint, so the visit cannot be replayed through
``choose_key``.  The deadline accounting is run over the recorded rows themselves, as the live
bot counted them: the real arrival observers (``_observe_cross_town_shopping_arrival``,
``bm_tour.observe``), then ``note_observed_progress``, ``stage_deadline_stop`` and
``note_decision`` on a real policy.  Its trace is checked against the recorded ``visit_stage``
of every row.

DECLARED CONSTRUCTED: the boards are doubles carrying the recorded town, gold, pack slot count
and open store (work_state reads the gold and one entry per used slot); the errands' records
are given the target their producer chose on the decision before (the recorded facts), as the
producers' own keys are not run; row 3158 is asked as the buy decision the stop replaced
(``shop:observe-and-leave``); the non-progressing errand repeats the last recorded buy board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from hengbot import bm_tour, town_visit_plan
from hengbot.policy import HengbotPolicy
from hengbot.policy_types import CrossTownShoppingExpedition
from hengbot.town_visit import town_visit

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-tour-deadline-1213" / "visit.json"
STOP_SEQUENCE = 3158
STOP = "town:blocked:stage-deadline:buy"
REPLACED = ("\x1b", "shop:observe-and-leave")
DEADLINE = town_visit_plan.STAGE_DEADLINES["buy"]
ROGUE = 6  # n1-a life-546 is an Amberite Rogue (player-class-types.h CLASS_ROGUE)


def load_rows():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["rows"]


def board(row):
    """DECLARED CONSTRUCTED: the recorded row as a town board."""
    slot = SimpleNamespace(tval=0, sval=0, count=1, aware=True, known=True, fully_known=False,
                           is_ego=False, artifact_id=0, is_cursed=False, pval=0, to_h=0,
                           to_d=0, to_a=0)
    store = (SimpleNamespace(store_type=row["store_type"], items=[])
             if row["store_type"] is not None else None)
    return SimpleNamespace(
        in_town=True, town_id=row["town"], floor_key=(0, 0, 0), turn=row["sequence"],
        store=store, player=SimpleNamespace(gold=row["gold"], recalling=False, class_id=ROGUE),
        inventory=[slot] * row["inventory_used"], equipment=[], grids={})


def give_errands(policy, previous):
    """The errands' records as their producers left them on the decision before."""
    shopping = previous["cross_town"] if previous else None
    if shopping is not None:
        if policy._cross_town_shopping is None:
            policy._cross_town_shopping = CrossTownShoppingExpedition(
                trigger_town_id=shopping["trigger_town_id"],
                blocking_categories=("identification-source:full",),
                shortage_costs={}, reserve=1000, required_gold=0,
                candidate_order=tuple(shopping["candidate_order"]))
        policy._cross_town_shopping.target_town_id = shopping["target_town_id"]
    recorded = previous["bm_tour"] if previous else None
    if recorded is not None and recorded["armed"]:
        tour = bm_tour.record(policy)
        if tour is None or tour.armed is None:
            tour = policy._bm_tour = bm_tour.BmTour(return_turn=0, armed=True,
                                                     origin=recorded["origin"],
                                                     why=recorded["why"])
        tour.seen = list(recorded["seen"])
        tour.target = recorded["target"]
    elif bm_tour.record(policy) is None:
        policy._bm_tour = bm_tour.BmTour(return_turn=0)


def decide(policy, row, key, reason):
    """One town decision's deadline accounting; the stop it would be, or None."""
    snapshot = board(row)
    policy._observe_cross_town_shopping_arrival(snapshot)
    bm_tour.observe(policy, snapshot)
    town_visit_plan.note_observed_progress(policy, snapshot)
    policy.last_reason = reason
    policy._decision_sequence = row["sequence"]
    stop = town_visit_plan.stage_deadline_stop(policy, snapshot, key)
    if stop is None:
        town_visit_plan.note_decision(policy, snapshot, key)
    return stop


def account(rows):
    """Run the recorded visit; (policy, stops by sequence, buy count before each decision,
    mismatches against the recorded trace and errand records)."""
    with contextlib.redirect_stdout(io.StringIO()):
        policy = HengbotPolicy()
    stops, counts, mismatches = {}, {}, []
    previous = None
    for row in rows:
        give_errands(policy, previous)
        key, reason = ((REPLACED if row["sequence"] == STOP_SEQUENCE
                        else (row["key"], row["reason"])))
        counts[row["sequence"]] = town_visit(policy).stage_decisions.get("buy", 0)
        with contextlib.redirect_stdout(io.StringIO()):
            stop = decide(policy, row, key, reason)
        if stop is not None:
            stops[row["sequence"]] = stop
        if row["sequence"] != STOP_SEQUENCE:
            trace = town_visit_plan.facts(policy)
            if {name: trace.get(name) for name in row["visit_stage"]} != row["visit_stage"]:
                mismatches.append(("trace", row["sequence"]))
            # The errands' records once given (the decision that opened each is the producer's).
            # The recorded build marked a town tried on its arrival; the mark is the shopping
            # key's since 2026-12-25 (not run here), the arrival the visit's own record.
            shopping = policy._cross_town_shopping
            arrived = {town for errand, town in town_visit(policy).errand_towns_reached
                       if errand == "cross-town-shopping"}
            if shopping is not None and arrived != set(row["cross_town"]["tried_towns"]):
                mismatches.append(("arrived_towns", row["sequence"]))
            tour = bm_tour.record(policy)
            if tour.armed and (tour.arrived != row["bm_tour"]["arrived"]):
                mismatches.append(("arrived", row["sequence"]))
        previous = row
    return policy, stops, counts, mismatches


class TourDeadline1213Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_rows()
        cls.policy, cls.stops, cls.counts, cls.mismatches = account(cls.rows)

    def test_the_accounting_follows_the_record(self):
        self.assertEqual(self.mismatches, [])
        self.assertEqual(self.rows[-1]["reason"], STOP)
        self.assertEqual(self.rows[-1]["town"], 1)
        self.assertEqual(self.rows[-1]["store_type"], 6)

    def test_each_leg_reached_a_town_its_errand_had_not(self):
        self.assertEqual(bm_tour.record(self.policy).arrived, [0, 1])
        self.assertEqual(town_visit(self.policy).errand_towns_reached,
                         {("cross-town-shopping", 0), ("cross-town-shopping", 1),
                          ("cross-town-shopping", 3), ("bm-tour", 0), ("bm-tour", 1)})

    def test_the_progressing_errands_do_not_stop_the_visit(self):
        self.assertEqual(self.stops, {})
        # Each new town starts the buy count again: 4 counted decisions a town at most.
        self.assertEqual({sequence: self.counts[sequence]
                          for sequence in (3121, 3131, 3140, 3151, STOP_SEQUENCE)},
                         {3121: 0, 3131: 0, 3140: 0, 3151: 0, STOP_SEQUENCE: 0})
        self.assertLessEqual(max(self.counts.values()), 4)

    def test_an_errand_stuck_in_one_town_still_stops(self):
        policy, _stops, _counts, _ = account(self.rows)
        stuck = self.rows[-1]
        for asked in range(1, DEADLINE + 2):
            with contextlib.redirect_stdout(io.StringIO()):
                stop = decide(policy, stuck, *REPLACED)
            if stop is not None:
                break
        self.assertEqual(stop, STOP)
        self.assertEqual(asked, DEADLINE)  # 3158 itself counted 1, then 17 more: the 18th stops

    def test_an_errand_going_back_to_a_town_it_reached_is_not_credited_again(self):
        policy, _stops, _counts, _ = account(self.rows)
        visit = town_visit(policy)
        visit.stage_decisions["buy"] = DEADLINE
        # A new circuit reaching town 0 again (the same errand) restarts nothing.
        town_visit_plan.note_errand_town(policy, "cross-town-shopping", 0)
        town_visit_plan.note_errand_town(policy, "bm-tour", 1)
        self.assertEqual(visit.stage_decisions["buy"], DEADLINE)
        # A town the errand had not reached does.
        town_visit_plan.note_errand_town(policy, "bm-tour", 3)
        self.assertEqual(visit.stage_decisions["buy"], 0)
        # A new visit forgets the reached towns.
        visit.begin(home_candidate_waiting=lambda: False)
        self.assertEqual(visit.errand_towns_reached, set())


if __name__ == "__main__":
    unittest.main()
