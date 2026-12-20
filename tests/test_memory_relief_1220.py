"""The decision loop relieves the heap after heavy decisions (the live bot's memory, 2026-12-20).

memory_relief.MemoryRelief collects after slow decisions and trims the heap on each floor
change; it reads and changes no policy state.
"""
from __future__ import annotations

import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs
import unittest

from hengbot.memory_relief import SLOW_DECISION_COLLECT_MS, MemoryRelief


class MemoryReliefTest(unittest.TestCase):
    def _relief(self):
        calls = []
        relief = MemoryRelief(collect=lambda: calls.append("collect"),
                              trim=lambda pad: calls.append(("trim", pad)),
                              clock=iter(range(100)).__next__)
        return relief, calls

    def test_fast_decisions_on_one_floor_do_nothing(self):
        relief, calls = self._relief()
        for _ in range(5):
            self.assertIsNone(relief.after_decision((1, 95, 0), 40.0))
        self.assertEqual(calls, [])

    def test_a_slow_decision_is_collected_after(self):
        relief, calls = self._relief()
        relief.after_decision((0, 0, 0), 10.0)
        timing = relief.after_decision((0, 0, 0), SLOW_DECISION_COLLECT_MS)
        self.assertEqual(calls, ["collect"])
        self.assertEqual(set(timing), {"memory_collect_ms"})

    def test_a_floor_change_collects_and_trims(self):
        relief, calls = self._relief()
        relief.after_decision((0, 0, 0), 10.0)
        timing = relief.after_decision((1, 95, 0), 10.0)
        self.assertEqual(calls, ["collect", ("trim", 0)])
        self.assertEqual(set(timing), {"memory_collect_ms", "memory_trim_ms"})

    def test_the_first_board_only_remembers_its_floor(self):
        relief, calls = self._relief()
        self.assertIsNone(relief.after_decision((1, 95, 0), 10.0))
        self.assertEqual(calls, [])

    def test_without_malloc_trim_a_floor_change_only_collects(self):
        calls = []
        relief = MemoryRelief(collect=lambda: calls.append("collect"), trim=None)
        relief._trim = None  # a C library without malloc_trim (Windows)
        relief.after_decision((0, 0, 0), 10.0)
        self.assertEqual(set(relief.after_decision((1, 1, 0), 10.0)), {"memory_collect_ms"})
        self.assertEqual(calls, ["collect"])


if __name__ == "__main__":
    unittest.main()
