"""scripts/lint_health_lint.py: a lint without a __main__ or its summary line, and a parked lint
test outside the baseline, fail (2026-12-10: step_gate_lint ran as a no-op at landing)."""

import tests  # noqa: F401

import unittest

import lint_health_lint as lint


class LintHealthLintTest(unittest.TestCase):
    def test_main_block_is_required(self):
        self.assertTrue(lint.has_main_block('def main():\n    return 0\n\n'
                                            'if __name__ == "__main__":\n    raise SystemExit(main())\n'))
        # step_gate_lint before 2026-12-10: functions only.
        self.assertFalse(lint.has_main_block('def analyze_repository():\n    return 0, 0, []\n'))
        self.assertFalse(lint.has_main_block('def main():\n    if __name__ == "__main__":\n        pass\n'))

    def test_summary_line_is_the_last_line_in_either_spelling(self):
        self.assertTrue(lint.summary_line_ok('step_gate_lint', 'x\nstep-gate-lint: 0 finding(s)\n\n'))
        self.assertTrue(lint.summary_line_ok('composed_key_lint', 'composed_key_lint: 0 finding(s)\n'))
        self.assertFalse(lint.summary_line_ok('magic_command_lint', ''))
        self.assertFalse(lint.summary_line_ok('reason_registry_lint',
                                              'reason-registry-lint: 0\nreport only: 894 reason shapes\n'))

    def test_every_repository_lint_has_a_main_block(self):
        self.assertEqual(lint.script_findings(lint.lint_scripts(), run=False), [])

    def test_parked_lint_tests_must_be_in_the_baseline_with_a_reason(self):
        text = ('tests.test_alpha.AlphaTest.test_a\n'
                'tests.test_step_gate_lint.StepGateLintTest.test_repository_census\n'
                'tests.test_policy_structure.PolicyStructureTest.test_b\n')
        parked = lint.parked_ids(text)
        self.assertEqual(parked, ['tests.test_step_gate_lint.StepGateLintTest.test_repository_census',
                                  'tests.test_policy_structure.PolicyStructureTest.test_b'])
        found, stale = lint.parked_findings(parked, {
            'tests.test_policy_structure.PolicyStructureTest.test_b': 'a reason',
            'tests.test_gone_lint.GoneTest.test_c': 'fixed since'})
        self.assertEqual(len(found), 1)
        self.assertIn('test_step_gate_lint', found[0])
        self.assertEqual(stale, ['tests.test_gone_lint.GoneTest.test_c'])
        found, _ = lint.parked_findings(parked[1:], {parked[1]: '  '})
        self.assertEqual(found, [f'{lint.BASELINE.name}: {parked[1]} has no reason'])

    def test_repository_baseline_covers_today_and_has_reasons(self):
        found, _ = lint.parked_findings(lint.parked_ids(lint.KNOWN_FAILURES.read_text(encoding='utf-8')),
                                        lint.load_baseline())
        self.assertEqual(found, [])
        self.assertNotIn('tests.test_step_gate_lint.StepGateLintTest.test_repository_census',
                         lint.load_baseline())


if __name__ == '__main__':
    unittest.main()
