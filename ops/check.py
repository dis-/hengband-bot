"""The landing check: every lint at zero, and zero unlisted failures in the selected test modules.

Owner decision 2026-12-10: a landing stops on any failing or erroring test id of the selected modules
that ``tests/KNOWN_FAILURES.txt`` does not list, whether or not main fails it too (the old gate
compared the branch with main, so a failure already on main passed forever).

Everything runs in ``tree`` (a checkout of the commit being landed), with that tree's own
``scripts/*_lint.py`` and ``scripts/known_failures_check.py``.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

LINT_TIMEOUT = 900


def tree_env(tree: Path) -> dict[str, str]:
    env = os.environ.copy()
    env['PYTHONPATH'] = os.pathsep.join(str(tree / part) for part in ('src', 'tests', 'scripts'))
    env.setdefault('PYTHONIOENCODING', 'utf-8')
    return env


# ---------------------------------------------------------------- lints
def discover_lints(tree: Path) -> list[Path]:
    """Every ``scripts/*_lint.py`` of the tree (discovered, never a fixed list)."""
    return sorted((tree / 'scripts').glob('*_lint.py'))


@dataclass
class LintResult:
    name: str
    returncode: int
    summary: str
    seconds: float


def run_lints(tree: Path, emit=print) -> list[LintResult]:
    out: list[LintResult] = []
    env = tree_env(tree)
    for script in discover_lints(tree):
        started = time.perf_counter()
        try:
            run = subprocess.run([sys.executable, str(script)], cwd=tree, env=env, capture_output=True,
                                 text=True, encoding='utf-8', errors='replace', timeout=LINT_TIMEOUT)
            code, text = run.returncode, (run.stdout + run.stderr)
        except subprocess.TimeoutExpired:
            code, text = -1, f'timeout after {LINT_TIMEOUT}s'
        lines = [line for line in text.splitlines() if line.strip()]
        summary = lines[-1].strip() if lines else '(no output)'
        result = LintResult(script.stem, code, summary, round(time.perf_counter() - started, 1))
        out.append(result)
        emit(f'LINT {"ok  " if code == 0 else "FAIL"} {script.stem} rc={code}: {summary}')
        if code:
            for line in lines[-8:-1]:
                emit(f'    {line}')
    emit(f'LINTS-END bad={sum(1 for result in out if result.returncode)}')
    return out


# ---------------------------------------------------------------- tests
def load_kfc(tree: Path):
    """The tree's own ``scripts/known_failures_check.py`` as a module."""
    path = tree / 'scripts' / 'known_failures_check.py'
    spec = importlib.util.spec_from_file_location(f'known_failures_check_{abs(hash(str(tree)))}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass
class TestResult:
    modules: list[str]
    tests: int
    failing: dict[str, str]
    unlisted: list[str]
    listed_now_passing: list[str]
    seconds: float


def run_tests(tree: Path, modules: list[str], workers: int = 2, batch: int = 6,
              log_dir: Path | None = None, emit=print) -> TestResult:
    kfc = load_kfc(tree)
    started = time.perf_counter()
    if not modules:
        emit('TESTS-END modules=0 tests=0 unlisted=0 listed-now-passing=0')
        return TestResult([], 0, {}, [], [], 0.0)
    progress = (lambda line: emit(f'  {line}'))
    failing, total = kfc.run_modules(modules, workers, batch, None, log_dir, progress)
    known, flaky = kfc.load_known(tree / 'tests' / 'KNOWN_FAILURES.txt')
    unlisted, passing = kfc.compare(failing, known, flaky, set(modules))
    seconds = round(time.perf_counter() - started, 1)
    for test_id in unlisted:
        emit(f'UNLISTED {failing[test_id]}: {test_id}')
    for test_id in passing:
        emit(f'NOW-PASSES (candidate to delete from KNOWN_FAILURES.txt): {test_id}')
    emit(f'TESTS-END modules={len(modules)} tests={total} failing={len(failing)} '
         f'unlisted={len(unlisted)} listed-now-passing={len(passing)} seconds={seconds:.0f}')
    return TestResult(list(modules), total, dict(sorted(failing.items())), unlisted, passing, seconds)


# ---------------------------------------------------------------- the whole check
@dataclass
class CheckResult:
    tree: str
    head: str
    lints: list[LintResult] = field(default_factory=list)
    selection: dict = field(default_factory=dict)
    tests: TestResult | None = None

    @property
    def lint_bad(self) -> int:
        return sum(1 for lint in self.lints if lint.returncode)

    @property
    def ok(self) -> bool:
        return self.lint_bad == 0 and self.tests is not None and not self.tests.unlisted

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {'ok': self.ok, 'lint_bad': self.lint_bad, **asdict(self)}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
