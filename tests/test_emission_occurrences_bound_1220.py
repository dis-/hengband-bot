"""The no-progress cycle record stays bounded (the live bot's memory growth, 2026-12-20).

``_emission_occurrences`` (policy_helpers._refuse_no_progress_cycle) kept one row per observed
state for the whole process: n1-c life-244's town-arrival checkpoints held 5430 rows (40.6 MB)
after 8478 decisions, about 0.7 rows and 5 MB per 1,000 decisions, the rate the viewing bots'
RSS grew.  Rows past EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT are now dropped.
"""
from __future__ import annotations

import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs
import unittest
from dataclasses import replace

import test_policy_town as town_fixture
from hengbot.model import STORE_HOME, Position
from hengbot.policy_constants import (
    EMISSION_OCCURRENCE_SWEEP_ROWS, EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT, WAIT_KEY,
)
from hengbot.policy_types import StoreVisit

# The measured life: about 6 game turns a decision (n1-c life-244 2026-12-20 09:41-10:18,
# 60,691 turns over 9,925 decisions).
TURNS_PER_DECISION = 6


def _board_at(outside, index: int):
    """The fixture board at a new cell and game turn for decision ``index``."""
    position = Position(1 + index // 150, 1 + index % 150)
    return replace(
        outside,
        turn=outside.turn + index * TURNS_PER_DECISION,
        player=replace(outside.player, position=position),
    )


class EmissionOccurrenceBoundTest(unittest.TestCase):
    def test_many_decisions_keep_the_record_bounded(self):
        policy, outside = town_fixture.NoSafeRecallDestinationTest()._fixture()
        decisions = 30_000
        largest = 0
        for index in range(decisions):
            policy._decision_sequence = index
            policy.last_reason = "explore"
            policy._refuse_no_progress_cycle(_board_at(outside, index), "8")
            largest = max(largest, len(policy._emission_occurrences))
        # Before the bound the record held one row per decision (30,000 here).  A row's surplus
        # grows TURNS_PER_DECISION - 1 a decision, so the rows of the last live_window decisions
        # can still refuse, and a sweep comes at most EMISSION_OCCURRENCE_SWEEP_ROWS rows later.
        live_window = EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT // (TURNS_PER_DECISION - 1) + 1
        self.assertLessEqual(largest, live_window + EMISSION_OCCURRENCE_SWEEP_ROWS)
        self.assertLess(largest, decisions // 8)

    def test_sweep_keeps_every_row_that_can_still_refuse(self):
        policy, outside = town_fixture.NoSafeRecallDestinationTest()._fixture()
        sequence, turn = 50_000, 900_000
        rows = {
            "recent": (sequence - 10, turn - 10, "8"),
            # 1000 decisions ago and LIMIT - 1 (LIMIT) more game turns than decisions since.
            "just inside": (sequence - 1000, turn - 1000 - EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT + 1,
                            "8"),
            "past": (sequence - 1000, turn - 1000 - EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT, "8"),
        }
        policy._emission_occurrences = dict(rows)
        policy._sweep_emission_occurrences(sequence, turn)
        self.assertEqual(set(policy._emission_occurrences), {"recent", "just inside"})

    def test_a_recent_store_cycle_still_refuses_after_many_decisions(self):
        # test_policy_equipment.test_abandon_blocked_marker_activates_no_progress_refusal's
        # cycle, after the record has been swept many times.
        policy, outside = town_fixture.NoSafeRecallDestinationTest()._fixture()
        for index in range(3 * EMISSION_OCCURRENCE_SWEEP_ROWS):
            policy._decision_sequence = index
            policy._refuse_no_progress_cycle(_board_at(outside, index), "8")
        start = 3 * EMISSION_OCCURRENCE_SWEEP_ROWS
        board = replace(outside, turn=outside.turn + start * TURNS_PER_DECISION)
        policy._store_visit = StoreVisit("equipment-transaction", "equipment-work", STORE_HOME)
        policy._decision_sequence = start
        policy.last_reason = "equipment-transaction:home-route-unavailable"
        self.assertEqual(policy._refuse_no_progress_cycle(board, WAIT_KEY), WAIT_KEY)
        policy._decision_sequence = start + 2
        policy._emission_previous_state = object()
        policy.last_reason = "equipment-transaction:abandon-blocked"
        self.assertEqual(policy._refuse_no_progress_cycle(board, WAIT_KEY), WAIT_KEY)
        self.assertEqual(policy.last_reason, "livelock:exhausted")


if __name__ == "__main__":
    unittest.main()
