#!/usr/bin/env python3
"""The lints themselves are live: every scripts/*_lint.py runs as a script, and no lint test hides.

2026-12-10 (maintainability review): scripts/step_gate_lint.py had no ``if __name__ == "__main__"``
block.  The landing flow runs every ``scripts/*_lint.py`` as a script and reads its exit code, so
the lint ran as a no-op and passed while seven census findings stood; its test
(tests.test_step_gate_lint) sat in tests/KNOWN_FAILURES.txt, where nothing looks.  This lint fails
(``bad`` > 0) when

(a) a ``scripts/*_lint.py`` has no ``__main__`` block, or, run as a script (as the landing flow
    runs it), does not end its output with the summary line: the last non-empty stdout line starts
    with the lint's name (``step_gate_lint:`` or ``step-gate-lint:``);
(b) tests/KNOWN_FAILURES.txt parks an id of a lint or structure test module
    (``tests.test_*_lint`` / ``tests.test_*_structure``) that ``lint_health_lint_baseline.json``
    does not list.  The baseline holds the ids parked on 2026-12-10, each with its reason; it only
    shrinks (an entry whose id left KNOWN_FAILURES is reported as stale: delete it).  An entry
    without a reason fails.

``--static`` skips running the lints (part (a) checks the ``__main__`` block only).
"""
from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
KNOWN_FAILURES = ROOT / 'tests' / 'KNOWN_FAILURES.txt'
BASELINE = SCRIPTS / 'lint_health_lint_baseline.json'
LABEL = 'lint-health-lint'
SELF = Path(__file__).resolve().name
LINT_TEST = re.compile(r'^tests\.test_\w+_(?:lint|structure)\.')
# A lint run longer than this is reported as a finding (the slowest took about 3 minutes, 2026-12-10).
RUN_TIMEOUT_SECONDS = 900


def lint_scripts(scripts: Path = SCRIPTS) -> list[Path]:
    return sorted(scripts.glob('*_lint.py'))


def has_main_block(source: str) -> bool:
    """A module-level ``if __name__ == "__main__":``."""
    for node in ast.parse(source).body:
        test = getattr(node, 'test', None)
        if (isinstance(node, ast.If) and isinstance(test, ast.Compare)
                and isinstance(test.left, ast.Name) and test.left.id == '__name__'
                and len(test.comparators) == 1 and isinstance(test.comparators[0], ast.Constant)
                and test.comparators[0].value == '__main__'):
            return True
    return False


def summary_line_ok(stem: str, stdout: str) -> bool:
    """The last non-empty stdout line starts with ``<stem>:`` in its ``_`` or ``-`` spelling."""
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return False
    return lines[-1].startswith((f'{stem}:', f'{stem.replace("_", "-")}:'))


def _run(path: Path) -> tuple[Path, int | None, str]:
    environment = dict(os.environ)
    environment['PYTHONPATH'] = os.pathsep.join(str(ROOT / part) for part in ('src', 'tests', 'scripts'))
    try:
        done = subprocess.run([sys.executable, str(path)], cwd=ROOT, env=environment,
                              capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=RUN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return path, None, ''
    return path, done.returncode, done.stdout


def script_findings(paths: list[Path], run: bool = True) -> list[str]:
    findings = []
    runnable = []
    for path in paths:
        if not has_main_block(path.read_text(encoding='utf-8')):
            findings.append(f'{path.name}: no `if __name__ == "__main__"` block (the landing flow runs it as a no-op)')
        elif path.name != SELF:
            runnable.append(path)
    if not run:
        return findings
    with ThreadPoolExecutor(max_workers=max(1, min(2, os.cpu_count() or 1))) as pool:
        for path, code, stdout in pool.map(_run, runnable):
            if code is None:
                findings.append(f'{path.name}: did not finish within {RUN_TIMEOUT_SECONDS} s')
            elif not summary_line_ok(path.stem, stdout):
                last = next((line for line in reversed(stdout.splitlines()) if line.strip()), '')
                findings.append(f'{path.name}: the last line is not the summary line '
                                f'"{path.stem.replace("_", "-")}: ..." (got {last[:80]!r})')
    return findings


def parked_ids(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if LINT_TEST.match(line.strip())]


def load_baseline(path: Path = BASELINE) -> dict[str, str]:
    return dict(json.loads(path.read_text(encoding='utf-8'))['parked']) if path.exists() else {}


def parked_findings(parked: list[str], baseline: dict[str, str]) -> tuple[list[str], list[str]]:
    """(findings, stale baseline ids)."""
    findings = [f'KNOWN_FAILURES parks lint/structure test {test_id} outside {BASELINE.name} '
                '(fix the test or the lint; the baseline only shrinks)'
                for test_id in parked if test_id not in baseline]
    findings += [f'{BASELINE.name}: {test_id} has no reason'
                 for test_id, reason in sorted(baseline.items()) if not str(reason).strip()]
    stale = sorted(set(baseline) - set(parked))
    return findings, stale


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    scripts = lint_scripts()
    findings = script_findings(scripts, run='--static' not in argv)
    parked = parked_ids(KNOWN_FAILURES.read_text(encoding='utf-8'))
    found, stale = parked_findings(parked, load_baseline())
    findings += found
    for finding in findings:
        print(f'{LABEL}: {finding}')
    for test_id in stale:
        print(f'{LABEL}: baseline entry no longer parked (delete it from {BASELINE.name}): {test_id}')
    print(f'{LABEL}: {len(scripts)} lint(s), {len(parked)} parked lint/structure test id(s), '
          f'{len(stale)} stale baseline entr(ies), bad={len(findings)}')
    return 1 if findings else 0


if __name__ == '__main__':
    raise SystemExit(main())
