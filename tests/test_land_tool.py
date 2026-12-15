"""ops/land.py: the test selection, the landing gate, the lint tiers and DECISIONS.md merge=union.

Owner decision 2026-12-13 (「縮める」): a landing runs the branch's own test modules and the test
modules added in the last 14 days that name a function the branch changed (at most 8, newest
first; a tool's function only in that tool's tests).  An own failure stops it; a sibling's is
printed as SIBLING-RED (coordinator 2026-12-13); tests/KNOWN_FAILURES.txt is not read.  The lints run
by tier (ops/check.py LINT_TIERS).  These tests build throwaway git repositories and start no
Python process: the lint and test runs are replaced by fakes.
"""
from __future__ import annotations

import contextlib
from datetime import date
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ops import check as checking  # noqa: E402
from ops import land  # noqa: E402
from ops import select_tests  # noqa: E402


def git(cwd: Path, *args: str, when: str | None = None) -> str:
    env = None
    if when:
        env = {**os.environ, 'GIT_AUTHOR_DATE': f'{when}T12:00:00', 'GIT_COMMITTER_DATE': f'{when}T12:00:00'}
    run = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace', env=env)
    if run.returncode:
        raise AssertionError(f'git {args}: {run.stderr}')
    return run.stdout.strip()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def init_repo(path: Path) -> None:
    git(path, 'init', '-q', '-b', 'main')
    git(path, 'config', 'user.email', 'fixture@example.invalid')
    git(path, 'config', 'user.name', 'fixture')
    git(path, 'config', 'core.autocrlf', 'false')


def commit_all(path: Path, message: str, when: str | None = None) -> None:
    git(path, 'add', '-A')
    git(path, 'commit', '-q', '-m', message, when=when)


THING_BASE = '''\
import functools


def alpha(x):
    return x + 1


@functools.lru_cache
def beta():
    return 2


class Thing:
    def gamma(self):
        def ranked():
            return 3
        return ranked()

    def __init__(self):
        self.value = 0


def doomed():
    return 4
'''


class DefNameTest(unittest.TestCase):
    """The function names a ``git diff -U0`` text changes, read from the AST of both sides."""

    def test_hunks_map_to_enclosing_functions_on_both_sides(self):
        diff = ('diff --git a/src/hengbot/thing.py b/src/hengbot/thing.py\n'
                '--- a/src/hengbot/thing.py\n+++ b/src/hengbot/thing.py\n'
                '@@ -5 +5 @@ def alpha(x):\n-    return x + 1\n+    return x + 2\n'
                '@@ -16,0 +17 @@ class Thing:\n+            pass\n'
                '@@ -23,2 +24,0 @@\n-def doomed():\n-    return 4\n'
                'diff --git a/scripts/gone.py b/scripts/gone.py\n'
                '--- a/scripts/gone.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-def vanished():\n-    pass\n')
        changes = select_tests.changed_lines(diff)
        self.assertEqual([(change.old_path, change.new_path) for change in changes],
                         [('src/hengbot/thing.py', 'src/hengbot/thing.py'), ('scripts/gone.py', None)])
        thing, gone = changes
        self.assertEqual(thing.old_lines, {5, 23, 24})
        self.assertEqual(thing.new_lines, {5, 17, 24, 25})   # the cut at 24 looks at 24 and 25
        self.assertEqual(gone.old_lines, {1, 2})
        tip = THING_BASE.replace('x + 1', 'x + 2').replace(
            '            return 3\n', '            return 3\n            pass\n')
        names = (select_tests.enclosing_defs(THING_BASE, thing.old_lines)
                 | select_tests.enclosing_defs(tip, thing.new_lines)
                 | select_tests.enclosing_defs('def vanished():\n    pass\n', gone.old_lines))
        self.assertEqual(names, {'alpha', 'gamma', 'ranked', 'doomed', 'vanished'})

    def test_a_decorator_line_belongs_to_its_function(self):
        self.assertEqual(select_tests.enclosing_defs(THING_BASE, {8}), {'beta'})

    def test_dunder_and_generic_names_are_not_searched(self):
        self.assertFalse(select_tests.meaningful('__init__'))
        self.assertFalse(select_tests.meaningful('main'))
        self.assertFalse(select_tests.meaningful('setUp'))
        self.assertTrue(select_tests.meaningful('_guardian_fight_viable'))
        pattern = select_tests.names_pattern(['alpha', '_beta'])
        self.assertEqual(pattern.findall('alpha(1); alphabet; self._beta; x_beta; beta'), ['alpha', '_beta'])

    def test_a_plain_word_found_everywhere_is_not_searched(self):
        limit = select_tests.PLAIN_WORD_HITS
        found_in = {f'tests/test_{index}.py': ['_town_key', 'observe'] for index in range(limit + 1)}
        self.assertEqual(select_tests.plain_words(['observe', '_town_key'], found_in), {'observe'})
        fewer = dict(list(found_in.items())[:limit])
        self.assertEqual(select_tests.plain_words(['observe', '_town_key'], fewer), set())


class ChooseTest(unittest.TestCase):
    """Own tests are never cut; siblings are 14 days old at most, newest first, at most ``ceiling``."""

    REFERENCE = date(2026, 12, 13)

    def test_cutoff_ceiling_and_order(self):
        candidates = {
            'tests.test_today': date(2026, 12, 13), 'tests.test_b_week': date(2026, 12, 6),
            'tests.test_a_week': date(2026, 12, 6), 'tests.test_edge': date(2026, 11, 29),
            'tests.test_old': date(2026, 11, 28), 'tests.test_own_too': date(2026, 12, 13),
        }
        selection = select_tests.choose(['tests.test_own_too', 'tests.test_own'], candidates, ceiling=3,
                                        reference=self.REFERENCE)
        self.assertEqual(selection.own, ['tests.test_own', 'tests.test_own_too'])
        # 14 days back (11-29) is still recent, 15 (11-28) is not; an own test is not a sibling.
        self.assertEqual(selection.sibling, ['tests.test_today', 'tests.test_a_week', 'tests.test_b_week',
                                             'tests.test_edge'])
        self.assertEqual(selection.selected, ['tests.test_own', 'tests.test_own_too', 'tests.test_today',
                                              'tests.test_a_week', 'tests.test_b_week'])
        self.assertEqual(selection.left_out, ['tests.test_edge'])
        self.assertEqual(selection.kept_siblings, ['tests.test_today', 'tests.test_a_week', 'tests.test_b_week'])

    def test_own_tests_run_above_the_ceiling(self):
        own = [f'tests.test_own{index}' for index in range(30)]
        selection = select_tests.choose(own, {'tests.test_s': self.REFERENCE}, ceiling=0, reference=self.REFERENCE)
        self.assertEqual(selection.selected, sorted(own))
        self.assertEqual(selection.left_out, ['tests.test_s'])

    def test_added_dates_keep_the_latest_add(self):
        text = '@@@2026-12-10\ntests/test_a.py\n\n@@@2026-11-01\ntests/test_a.py\ntests/test_b.py\n'
        self.assertEqual(select_tests.parse_added_dates(text),
                         {'tests/test_a.py': date(2026, 12, 10), 'tests/test_b.py': date(2026, 11, 1)})


class SelectForRepositoryTest(unittest.TestCase):
    """``select_for`` on a throwaway repository with dated commits."""

    def test_own_and_recent_siblings_that_name_a_changed_function(self):
        with tempfile.TemporaryDirectory(prefix='land-select-') as directory:
            repo = Path(directory)
            init_repo(repo)
            write(repo / 'src' / 'hengbot' / 'thing.py', THING_BASE)
            write(repo / 'tests' / 'test_old.py', 'from hengbot.thing import alpha\nalpha(1)\n')
            commit_all(repo, 'old', when='2026-11-01')
            write(repo / 'tests' / 'test_recent.py', 'from hengbot import thing\nthing.alpha(1)\n')
            write(repo / 'tests' / 'test_beta.py', 'from hengbot.thing import beta\n')
            write(repo / 'tests' / 'test_word.py', 'alphabet = 1\n')
            write(repo / 'tests' / 'helper.py', 'alpha = 1\n')
            write(repo / 'scripts' / 'some_tool.py', 'def tool_func():\n    return 1\n')
            write(repo / 'ops' / 'check.py', 'def gate_func():\n    return 1\n')
            write(repo / 'tests' / 'test_some_tool.py', 'import some_tool\nsome_tool.tool_func()\n')
            write(repo / 'tests' / 'test_ops_check.py', 'from ops import check\ncheck.gate_func()\n')
            # A recorded bot test that happens to say the tools' function names but not the tools.
            write(repo / 'tests' / 'test_bot_recorded.py', 'tool_func = gate_func = None  # check\n')
            commit_all(repo, 'recent', when='2026-12-05')
            git(repo, 'checkout', '-q', '-b', 'topic')
            write(repo / 'src' / 'hengbot' / 'thing.py', THING_BASE.replace('x + 1', 'x + 2'))
            write(repo / 'scripts' / 'some_tool.py', 'def tool_func():\n    return 2\n')
            write(repo / 'ops' / 'check.py', 'def gate_func():\n    return 2\n')
            write(repo / 'tests' / 'test_own.py', 'import unittest\n')
            commit_all(repo, 'change alpha and the tools', when='2026-12-13')
            selection = select_tests.select_for('topic', 'main', cwd=repo)
        self.assertEqual(selection.changed_defs, ['alpha', 'gate_func', 'tool_func'])
        self.assertEqual(selection.own, ['tests.test_own'])
        # test_old names alpha but was added 42 days before the tip; test_word only says alphabet;
        # helper.py is not a test module; test_bot_recorded names the tools' functions but neither
        # imports nor names the tool modules.
        self.assertEqual(selection.sibling, ['tests.test_ops_check', 'tests.test_recent', 'tests.test_some_tool'])
        self.assertEqual(selection.hits, {'tests.test_recent': ['alpha'], 'tests.test_some_tool': ['tool_func'],
                                          'tests.test_ops_check': ['gate_func']})
        self.assertEqual(selection.reference, '2026-12-13')

    def test_an_ops_tool_is_named_through_ops(self):
        reference = select_tests.tool_reference('ops/check.py')
        self.assertTrue(reference.search('from ops import land, check\n'))
        self.assertTrue(reference.search('ops.check.run_lints'))
        self.assertFalse(reference.search('self.check(x)  # a check'))
        self.assertTrue(select_tests.tool_reference('scripts/weight_halt_lint.py').search('import weight_halt_lint'))


class CheckGateTest(unittest.TestCase):
    """``land.py check``: blocking lints, report-only and dropped lints, and every test failure blocks."""

    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix='land-fixture-'))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        repo = self.directory / 'repo'
        repo.mkdir()
        init_repo(repo)
        for name in ('block_lint', 'report_lint', 'dropped_lint'):
            write(repo / 'scripts' / f'{name}.py', f"print('{name}: ok')\n")
        write(repo / 'src' / 'hengbot' / 'thing.py', 'def value():\n    return 1\n')
        write(repo / 'tests' / 'test_thing.py', 'from hengbot import thing\nthing.value()\n')
        write(repo / 'tests' / 'test_elsewhere.py', 'import unittest\n')
        write(repo / 'tests' / 'KNOWN_FAILURES.txt', '# frozen\ntests.test_thing.ThingTest.test_value\n')
        commit_all(repo, 'base')
        git(repo, 'checkout', '-q', '-b', 'topic')
        write(repo / 'src' / 'hengbot' / 'thing.py', 'def value():\n    return 2\n')
        write(repo / 'tests' / 'test_own.py', 'import unittest\n')
        commit_all(repo, 'change value')
        self.repo = repo
        self.lint_codes = {'block_lint': 0, 'report_lint': 0, 'dropped_lint': 0}
        self.failures: dict[str, str] = {}
        self.ran_lints: list[str] = []
        self.ran_modules: list[str] = []
        tiers = {'block_lint': (checking.BLOCK, 'fixture'), 'report_lint': (checking.REPORT, 'fixture'),
                 'dropped_lint': (checking.DROP, 'fixture')}
        # The merge's lint list (guard-tools pdca_merge.py), read by ops/check.py merge_gate_lints.
        self.guard = self.directory / 'guard'
        self.merge_lints(('block_lint',))
        self.import_ok = True
        self.manifest = None        # None: no regeneration; else (ok, text written into a tracked file)
        patches = [mock.patch.dict(checking.LINT_TIERS, tiers),
                   mock.patch.object(checking, 'run_lint_process', side_effect=self.fake_lint),
                   mock.patch.object(checking, 'run_import_check', side_effect=lambda tree, emit: self.import_ok),
                   mock.patch.object(land, 'write_manifest', side_effect=self.fake_manifest),
                   mock.patch.object(checking, 'load_runner', return_value=self)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def merge_lints(self, names) -> None:
        listed = ', '.join(f'"{name}"' for name in names)
        write(self.guard / 'pdca_merge.py',
              f'def main():\n    for lint in ({listed},):\n        script = lint\n')

    def fake_manifest(self, tree):
        if self.manifest is None:
            return True
        ok, text = self.manifest
        if text:
            write(Path(tree) / 'src' / 'hengbot' / 'thing.py', text)
        return ok

    def fake_lint(self, script, tree, env):
        name = Path(script).stem
        self.ran_lints.append(name)
        code = self.lint_codes.get(name, 0)
        return code, f'{name}: bad={code}\n'

    def run_modules(self, modules, workers, batch, timings, log_dir, progress):
        self.ran_modules = list(modules)
        return dict(self.failures), len(modules)

    def run_check(self) -> tuple[int, str, dict]:
        out = self.directory / 'result.json'
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = land.main(['check', 'topic', '--repo', str(self.repo), '--tree', str(self.repo),
                              '--out', str(out), '--guard-tools', str(self.guard)])
        return code, stream.getvalue(), json.loads(out.read_text(encoding='utf-8'))

    def last_line(self, text: str) -> str:
        return text.strip().splitlines()[-1]

    # 2026-12-15 gate-align-1215: the check gives the merge's (pdca_merge.py's) verdict.
    def test_a_report_lint_the_merge_blocks_on_blocks_here(self):
        """The 12-15 holds: town_structure_lint was REPORT here (CHECK-OK) and stopped pdca_merge."""
        self.merge_lints(('block_lint', 'report_lint'))
        self.lint_codes['report_lint'] = 1
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('LINT promoted report_lint: pdca_merge.py blocks on it', text)
        self.assertIn('LINT FAIL report_lint rc=1', text)
        self.assertEqual(self.last_line(text), 'GATE-FAILED lints:report_lint')
        self.assertFalse(result['ok'])

    def test_a_lint_the_merge_lists_without_a_script_fails(self):
        self.merge_lints(('block_lint', 'gone_lint'))
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('LINT FAIL gone_lint rc=missing', text)
        self.assertEqual(self.last_line(text), 'GATE-FAILED lints:gone_lint')

    def test_without_the_merge_script_the_table_decides_and_says_so(self):
        (self.guard / 'pdca_merge.py').unlink()
        self.lint_codes['report_lint'] = 1
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertIn('MERGE-GATE unknown', text)

    def test_a_failing_import_check_fails_before_the_lints(self):
        self.import_ok = False
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertEqual(self.ran_lints, [])
        self.assertEqual(self.last_line(text), 'GATE-FAILED import')

    def test_a_green_check_ends_with_gate_ok(self):
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertEqual(self.last_line(text), 'GATE-OK')

    def test_a_stale_manifest_is_reported_and_the_tree_is_put_back(self):
        self.manifest = (True, 'def value():\n    return 3\n')
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertIn('MANIFEST-STALE src/hengbot/thing.py', text)
        self.assertEqual(git(self.repo, 'status', '--porcelain', '--untracked-files=no'), '')
        self.assertEqual(self.last_line(text), 'GATE-OK')

    def test_a_failing_manifest_regeneration_fails(self):
        self.manifest = (False, 'def value():\n    return 3\n')
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertEqual(git(self.repo, 'status', '--porcelain', '--untracked-files=no'), '')
        self.assertEqual(self.last_line(text), 'GATE-FAILED manifest')

    def test_green_selection_passes_and_dropped_lints_do_not_run(self):
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertEqual(self.ran_modules, ['tests.test_own', 'tests.test_thing'])
        self.assertNotIn('dropped_lint', self.ran_lints)
        self.assertIn('LINT skip dropped_lint', text)
        self.assertIn('TESTS-END modules=2 tests=2 failing=0 own=0 sibling=0', text)
        self.assertIn('CHECK-OK', text)
        self.assertTrue(result['ok'])

    def test_a_sibling_failure_is_reported_and_does_not_block(self):
        self.failures = {'tests.test_thing.ThingTest.test_value': 'FAIL'}
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertIn('SIBLING-RED: tests.test_thing.ThingTest.test_value [FAIL]', text)
        self.assertIn('TESTS-END modules=2 tests=2 failing=1 own=0 sibling=1', text)
        self.assertIn('CHECK-OK', text)
        self.assertNotIn('UNLISTED', text)
        self.assertEqual(result['tests']['sibling_failing'], ['tests.test_thing.ThingTest.test_value'])
        self.assertTrue(result['ok'])

    def test_an_own_failure_blocks(self):
        self.failures = {'tests.test_own (import)': 'ERROR', 'tests.test_thing.ThingTest.test_value': 'FAIL'}
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('FAIL: tests.test_own (import) [ERROR] (own)', text)
        self.assertIn('SIBLING-RED: tests.test_thing.ThingTest.test_value [FAIL]', text)
        self.assertIn('CHECK-FAILED tests', text)
        self.assertIn('LAND-RC=1', text)

    def test_a_report_only_lint_reports_and_does_not_block(self):
        self.lint_codes['report_lint'] = 1
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertIn('LINT REPORT: report_lint rc=1', text)
        self.assertIn('LINTS-END bad=0 reported=1', text)
        self.assertEqual(result['lint_reported'], 1)

    def test_a_blocking_lint_stops_before_the_tests(self):
        self.lint_codes['block_lint'] = 1
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('LINT FAIL block_lint rc=1', text)
        self.assertIn('CHECK-FAILED lints', text)
        self.assertIsNone(result['tests'])
        self.assertEqual(self.ran_modules, [])

    def test_an_unclassified_lint_blocks(self):
        write(self.repo / 'scripts' / 'new_lint.py', "print('new_lint: bad=1')\n")
        commit_all(self.repo, 'a new lint')
        self.lint_codes['new_lint'] = 1
        code, text, _ = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('LINT unclassified new_lint', text)
        self.assertIn('LINT FAIL new_lint rc=1', text)


class LintTierTableTest(unittest.TestCase):
    """Every lint of this repository has a row, and the table names no lint that is gone."""

    def test_rows_match_the_scripts(self):
        scripts = {path.stem for path in checking.discover_lints(ROOT)}
        self.assertEqual(sorted(scripts - set(checking.LINT_TIERS)), [])
        self.assertEqual(sorted(set(checking.LINT_TIERS) - scripts), [])
        self.assertTrue(all(tier in (checking.BLOCK, checking.REPORT, checking.DROP) and reason
                            for tier, reason in checking.LINT_TIERS.values()))

    def test_every_lint_the_merge_blocks_on_blocks_in_the_table(self):
        """2026-12-15: the table and guard-tools pdca_merge.py give one verdict (run-time promotion is the net)."""
        merge = checking.merge_gate_lints(land.DEFAULT_GUARD_TOOLS)
        if merge is None:
            self.skipTest(f'no {checking.MERGE_SCRIPT} under {land.DEFAULT_GUARD_TOOLS}')
        self.assertEqual(sorted(name for name in merge if checking.tier_of(name) != checking.BLOCK), [])


class DecisionsUnionMergeTest(unittest.TestCase):
    """``DECISIONS.md merge=union`` gives what the old landing scripts' sed gave when both append a row."""

    HEAD = '# Decisions\n| date | what |\n|---|---|\n'
    OLD = '| 12-01 | old row |\n'

    def merged(self, directory: Path, mode: str, main_text: str, branch_text: str) -> str:
        """DECISIONS.md after rebasing a branch onto main, the old sed way or by merge=union."""
        repo = directory / mode
        repo.mkdir()
        init_repo(repo)
        if mode == 'union':
            shutil.copy(ROOT / '.gitattributes', repo / '.gitattributes')
        write(repo / 'DECISIONS.md', self.HEAD + self.OLD)
        commit_all(repo, 'base')
        git(repo, 'checkout', '-q', '-b', 'topic')
        write(repo / 'DECISIONS.md', branch_text)
        commit_all(repo, 'branch row')
        git(repo, 'checkout', '-q', 'main')
        write(repo / 'DECISIONS.md', main_text)
        commit_all(repo, 'main row')
        git(repo, 'checkout', '-q', 'topic')
        rebase = subprocess.run(['git', 'rebase', 'main'], cwd=repo, capture_output=True, text=True)
        path = repo / 'DECISIONS.md'
        if mode == 'sed':
            self.assertNotEqual(rebase.returncode, 0, 'without the attribute the rows conflict')
            # The old scripts: sed -i '/^<<<<<<< /d;/^=======$/d;/^>>>>>>> /d' DECISIONS.md
            kept = [line for line in path.read_text(encoding='utf-8').splitlines(keepends=True)
                    if not line.startswith(('<<<<<<< ', '>>>>>>> ')) and line.rstrip('\n') != '=======']
            path.write_text(''.join(kept), encoding='utf-8', newline='\n')
            git(repo, 'add', 'DECISIONS.md')
            subprocess.run(['git', '-c', 'core.editor=true', 'rebase', '--continue'], cwd=repo,
                           capture_output=True, text=True, check=True)
        else:
            self.assertEqual(rebase.returncode, 0, rebase.stdout + rebase.stderr)
        return path.read_text(encoding='utf-8')

    def test_append_a_row_on_both_sides(self):
        main_row, branch_row = '| 12-09 | main row |\n', '| 12-10 | branch row |\n'
        with tempfile.TemporaryDirectory(prefix='land-union-') as directory:
            texts = (self.HEAD + self.OLD + main_row, self.HEAD + self.OLD + branch_row)
            sed = self.merged(Path(directory), 'sed', *texts)
            union = self.merged(Path(directory), 'union', *texts)
        self.assertEqual(union, sed)
        self.assertEqual(union, self.HEAD + self.OLD + main_row + branch_row)

    def test_insert_a_row_at_the_top_on_both_sides(self):
        """DECISIONS.md is newest first: both sides add their row right under the header."""
        main_row, branch_row = '| 12-09 | main row |\n', '| 12-10 | branch row |\n'
        with tempfile.TemporaryDirectory(prefix='land-union-') as directory:
            texts = (self.HEAD + main_row + self.OLD, self.HEAD + branch_row + self.OLD)
            sed = self.merged(Path(directory), 'sed', *texts)
            union = self.merged(Path(directory), 'union', *texts)
        self.assertEqual(union, sed)
        self.assertEqual(union, self.HEAD + main_row + branch_row + self.OLD)

    def test_the_attribute_is_set_for_decisions(self):
        check = subprocess.run(['git', 'check-attr', 'merge', '--', 'DECISIONS.md'], cwd=ROOT,
                               capture_output=True, text=True)
        self.assertEqual(check.stdout.strip(), 'DECISIONS.md: merge: union')


if __name__ == '__main__':
    unittest.main()
