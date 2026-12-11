"""The carried rod keepers before 2026-12-11, for a replay recorded under them.

Until 2026-12-11 teleport_away_carry and deep_detection_rod ``retained_count`` kept the whole carried
stack; since then they keep ``CARRY_RODS`` (1 and 3) and the rods past them are surplus that the
weight relief and the Magic shop's device sale sell first (tests/test_n1a_546_rod_hoard_1211_recorded.py).
A recorded visit whose character carries more rods than that and whose own subject is something else
replays under the rule it was recorded with: ``patches()`` puts the whole-stack keepers back (a
DECLARED CONSTRUCTED condition of the test that uses it).
"""
from contextlib import ExitStack
from unittest import mock

from hengbot import deep_detection_rod, teleport_away_carry

# More rods than any stack holds: ``min(item.count, WHOLE_STACK)`` is the whole stack.
WHOLE_STACK = 10**6


def patches() -> ExitStack:
    stack = ExitStack()
    stack.enter_context(mock.patch.object(teleport_away_carry, "CARRY_RODS", WHOLE_STACK))
    stack.enter_context(mock.patch.object(deep_detection_rod, "CARRY_RODS", WHOLE_STACK))
    return stack
