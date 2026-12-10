"""ops/land.py: test selection, the zero-unlisted-failures check, and DECISIONS.md merge=union.

Owner decision 2026-12-10: a landing runs the changed files' tests and the test modules that import
them, and stops on any failure tests/KNOWN_FAILURES.txt does not list.  These tests build throwaway
git repositories; nothing touches the real repository or the server.
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ops import land  # noqa: E402
from ops import select_tests  # noqa: E402


def git(cwd: Path, *args: str) -> str:
    run = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace')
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


def commit_all(path: Path, message: str) -> None:
    git(path, 'add', '-A')
    git(path, 'commit', '-q', '-m', message)


class ImportScanTest(unittest.TestCase):
    def test_absolute_relative_and_bare_helper_imports(self):
        known = {'hengbot', 'hengbot.a', 'hengbot.b', 'hengbot.c', 'tests.support', 'tests.test_x',
                 'scripts.some_lint', 'ops.land'}
        source = ('import hengbot.a\nfrom hengbot import b\nfrom . import c\nimport support\n'
                  'import some_lint\nfrom ops import land\n'
                  'def f():\n    from hengbot.missing import thing\n')
        self.assertEqual(select_tests.imports_of(source, 'hengbot.z', known),
                         {'hengbot', 'hengbot.a', 'hengbot.b', 'hengbot.c', 'tests.support',
                          'scripts.some_lint', 'ops.land'})

    def test_selection_order_one_level_hubs_and_ceiling(self):
        graph = select_tests.Graph({
            'hengbot.changed': set(), 'hengbot.user': {'hengbot.changed'},
            'hengbot.hub': {'hengbot.changed'}, 'hengbot.other': set(),
            'tests.test_own': {'hengbot.changed'},
            'tests.test_two': {'hengbot.changed', 'tests.test_own'},
            'tests.test_direct_b': {'hengbot.changed'},
            'tests.test_via_user': {'hengbot.user'},
            'tests.test_via_hub_only': {'hengbot.hub'},
            'tests.test_hub_fan1': {'hengbot.hub'}, 'tests.test_unrelated': {'hengbot.other'},
        })
        changed = ['src/hengbot/changed.py', 'tests/test_own.py', 'README.md']
        selection = select_tests.select(graph, changed, ceiling=100, hub_fanin=2)
        self.assertEqual(selection.changed_tests, ['tests.test_own'])
        # Most changed modules imported first, then by name.
        self.assertEqual(selection.direct, ['tests.test_two', 'tests.test_direct_b'])
        # hengbot.hub has 2 test importers (== hub_fanin, not above) so it carries; lower it to 1.
        selection = select_tests.select(graph, changed, ceiling=100, hub_fanin=1)
        self.assertEqual(selection.one_level, ['tests.test_via_user'])
        cut = select_tests.select(graph, changed, ceiling=2, hub_fanin=1)
        self.assertEqual(cut.selected, ['tests.test_own', 'tests.test_two'])
        self.assertEqual(cut.left_out, ['tests.test_direct_b', 'tests.test_via_user'])
        # The branch's own tests run even above the ceiling.
        self.assertEqual(select_tests.select(graph, changed, ceiling=0).selected, ['tests.test_own'])


class CheckStopsOnUnlistedFailureTest(unittest.TestCase):
    """A throwaway repository with a seeded failing test; ``check`` must stop unless it is listed."""

    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix='land-fixture-'))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        repo = self.directory / 'repo'
        repo.mkdir()
        init_repo(repo)
        for name in ('known_failures_check.py', 'test_timing_runner.py'):
            shutil.copy(ROOT / 'scripts' / name, repo / 'scripts' / name) if (repo / 'scripts').exists() \
                else ((repo / 'scripts').mkdir(), shutil.copy(ROOT / 'scripts' / name, repo / 'scripts' / name))
        write(repo / 'scripts' / 'fixture_lint.py', "print('fixture_lint: 0 finding(s) bad=0')\n")
        write(repo / 'src' / 'hengbot' / '__init__.py', '')
        write(repo / 'src' / 'hengbot' / 'thing.py', 'VALUE = 1\n')
        write(repo / 'tests' / '__init__.py', '')
        write(repo / 'tests' / 'test_thing.py',
              'import unittest\nfrom hengbot import thing\n\n\nclass ThingTest(unittest.TestCase):\n'
              '    def test_value(self):\n        self.assertEqual(thing.VALUE, 1)\n')
        write(repo / 'tests' / 'test_elsewhere.py',
              'import unittest\n\n\nclass ElsewhereTest(unittest.TestCase):\n'
              '    def test_fails_but_not_selected(self):\n        self.fail("never selected")\n')
        write(repo / 'tests' / 'KNOWN_FAILURES.txt', '# fixture\n')
        commit_all(repo, 'base')
        git(repo, 'checkout', '-q', '-b', 'topic')
        write(repo / 'src' / 'hengbot' / 'thing.py', 'VALUE = 2\n')  # seeds the failure of test_value
        commit_all(repo, 'change thing')
        self.repo = repo

    def run_check(self) -> tuple[int, str, dict]:
        out = self.directory / 'result.json'
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = land.main(['check', 'topic', '--repo', str(self.repo), '--tree', str(self.repo),
                              '--out', str(out)])
        return code, stream.getvalue(), json.loads(out.read_text(encoding='utf-8'))

    def test_unlisted_failure_stops_the_check(self):
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('LINTS-END bad=0', text)
        self.assertIn('UNLISTED FAIL: tests.test_thing.ThingTest.test_value', text)
        self.assertIn('LAND-RC=1', text)
        self.assertEqual(result['tests']['modules'], ['tests.test_thing'])
        self.assertFalse(result['ok'])

    def test_listed_failure_passes_the_check(self):
        write(self.repo / 'tests' / 'KNOWN_FAILURES.txt',
              '# fixture\ntests.test_thing.ThingTest.test_value\n')
        commit_all(self.repo, 'list the failure')
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_OK, text)
        self.assertIn('TESTS-END modules=1 tests=1 failing=1 unlisted=0', text)
        self.assertIn('LAND-RC=0', text)
        self.assertTrue(result['ok'])

    def test_a_failing_lint_stops_before_the_tests(self):
        write(self.repo / 'scripts' / 'broken_lint.py', "print('broken_lint: 1 finding bad=1')\nraise SystemExit(1)\n")
        commit_all(self.repo, 'a red lint')
        code, text, result = self.run_check()
        self.assertEqual(code, land.RC_CHECK_FAILED, text)
        self.assertIn('LINT FAIL broken_lint rc=1', text)
        self.assertIn('LINTS-END bad=1', text)
        self.assertIsNone(result['tests'])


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
