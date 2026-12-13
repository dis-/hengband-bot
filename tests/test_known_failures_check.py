"""known_failures_check: the landing's test runner (ids from unittest output, lanes, exit code).

Owner 2026-12-13 「既知の失敗の一覧も使うのをやめます」: every failure counts; tests/KNOWN_FAILURES.txt
is frozen and not read.  Fake results only: no suite runs here."""

import tests  # noqa: F401
import contextlib
import io
import sys
from pathlib import Path
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import known_failures_check as check  # noqa: E402

STDERR = '''\
======================================================================
ERROR: test_a (tests.test_x.Alpha.test_a)
----------------------------------------------------------------------
Traceback (most recent call last):
======================================================================
FAIL: test_b (tests.test_x.Alpha.test_b) (case=1)
----------------------------------------------------------------------
======================================================================
FAIL: test_b (tests.test_x.Alpha.test_b) (case=2)
----------------------------------------------------------------------
======================================================================
ERROR: setUpClass (tests.test_y.Beta)
----------------------------------------------------------------------
======================================================================
ERROR: test_z (unittest.loader._FailedTest.test_z)
----------------------------------------------------------------------
'''


class KnownFailuresCheckTest(unittest.TestCase):
    def test_headers_become_ids(self):
        self.assertEqual(check.parse_failures(STDERR), {
            'tests.test_x.Alpha.test_a': 'ERROR',
            'tests.test_x.Alpha.test_b': 'FAIL',
            'tests.test_y.Beta (setUpClass)': 'ERROR',
            'tests.test_z (import)': 'ERROR',
        })
        self.assertEqual(check.module_of('tests.test_y.Beta (setUpClass)'), 'tests.test_y')
        self.assertEqual(check.module_of('tests.test_z (import)'), 'tests.test_z')

    def test_every_failure_fails_the_run_and_the_list_is_not_read(self):
        failing = {'tests.test_x.Alpha.test_a': 'ERROR'}
        stream = io.StringIO()
        with mock.patch.object(check, 'run_modules', return_value=(failing, 3)), \
                mock.patch.object(Path, 'read_text', side_effect=AssertionError('read a file')), \
                contextlib.redirect_stdout(stream):
            self.assertEqual(check.main(['test_x']), 1)
        self.assertIn('FAIL: tests.test_x.Alpha.test_a [ERROR]', stream.getvalue())
        with mock.patch.object(check, 'run_modules', return_value=({}, 3)), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check.main(['test_x']), 0)
        self.assertFalse(hasattr(check, 'load_known'))

    def test_lanes_cap_at_two_and_keep_the_serial_modules_together(self):
        modules = [f'tests.test_m{index:02d}' for index in range(7)] + sorted(check.SERIAL_MODULES)
        plan = check.lanes(modules, 2, 3, {})
        self.assertEqual(len(plan), 2)
        self.assertEqual(sorted(plan[0][0]), sorted(check.SERIAL_MODULES))
        batched = [module for lane in plan for batch in lane for module in batch]
        self.assertEqual(sorted(batched), sorted(modules))
        self.assertTrue(all(len(batch) <= 3 for lane in plan for batch in lane[1:]))


if __name__ == '__main__':
    unittest.main()
