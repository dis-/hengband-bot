#!/usr/bin/env python3
"""Run test modules and print every failing test id (the landing's test runner).

Owner 2026-12-13 (「縮める」): the list of known failures is no longer used.  ``tests/KNOWN_FAILURES.txt``
is frozen as of 2026-12-13 and nothing here reads or writes it; every failure of a module that ran
is a failure (exit code 1).  The file name is kept because ops/check.py and the implementers call it.

    python scripts/known_failures_check.py tests.test_a test_b      # these modules

The modules run through ``scripts/test_timing_runner.py`` (its exclusions, its isolated history
and runtime directories) in batches of ``--batch`` modules, on at most two lanes (``--workers``,
capped at 2), so at most two test processes run at a time.  A failing or erroring id is
``tests.test_x.Class.test_name``, or the module's ``tests.test_x.Class (setUpClass)`` /
``(setUpModule)`` / ``tests.test_x (import)`` / ``(crash)``.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
TESTS = ROOT / 'tests'
MAX_WORKERS = 2
DEFAULT_BATCH = 40
BATCH_TIMEOUT = 3600
# Mutually serial modules (test_parallel_runner.SERIAL_MODULES) run in one batch of their own.
SERIAL_MODULES = frozenset({
    'tests.test_absorbing_states', 'tests.test_cli', 'tests.test_latch_onset_capture',
    'tests.test_policy_structure',
})

_HEADER = re.compile(r'^(FAIL|ERROR): (\S+) \(([^)\r\n]+)\)(?: \[[^\r\n]*\])?(?: \([^\r\n]*\))?\r?$',
                     re.MULTILINE)
_FAILED_IMPORT = 'unittest.loader._FailedTest.'


# ---------------------------------------------------------------- ids
def normalize(name: str, identity: str) -> str:
    """One id for a FAIL/ERROR header ``<name> (<identity>)``."""
    if identity.startswith(_FAILED_IMPORT):
        module = identity[len(_FAILED_IMPORT):]
        return f'{module if module.startswith("tests.") else "tests." + module} (import)'
    if name in ('setUpClass', 'tearDownClass', 'setUpModule', 'tearDownModule'):
        return f'{identity} ({name})'
    return identity


def parse_failures(stderr: str) -> dict[str, str]:
    """id -> ``FAIL`` / ``ERROR`` from unittest's output (subTests fold into their test)."""
    out: dict[str, str] = {}
    for match in _HEADER.finditer(stderr):
        out.setdefault(normalize(match.group(2), match.group(3)), match.group(1))
    return out


def module_of(test_id: str) -> str:
    return '.'.join(test_id.split(' ', 1)[0].split('.')[:2])


# ---------------------------------------------------------------- running
def normalize_modules(values) -> list[str]:
    out = []
    for value in values:
        for item in value.split(','):
            name = item.strip()
            if not name:
                continue
            name = Path(name).stem if name.endswith('.py') else name
            out.append(name if name.startswith('tests.') else f'tests.{name}')
    return list(dict.fromkeys(out))


def _weights(path: Path | None) -> dict[str, float]:
    candidates = [path] if path else [ROOT / 'jsonlog' / 'test-parallel-timings.json',
                                      ROOT / 'jsonlog' / 'test-timings.json']
    for candidate in candidates:
        try:
            payload = json.loads(candidate.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        totals: dict[str, float] = {}
        for row in payload.get('tests', []):
            module = module_of(str(row['id']))
            totals[module] = totals.get(module, 0.0) + float(row['seconds'])
        if totals:
            return totals
    return {}


def lanes(modules: list[str], workers: int, batch: int, weights: dict[str, float]) -> list[list[list[str]]]:
    """Per lane, its batches (each one test process)."""
    serial = [module for module in modules if module in SERIAL_MODULES]
    rest = [module for module in modules if module not in SERIAL_MODULES]
    default = sorted(weights.values())[len(weights) // 2] if weights else 1.0
    totals = [0.0] * workers
    assigned: list[list[str]] = [[] for _ in range(workers)]
    if serial:
        totals[0] += sum(weights.get(module, default) for module in serial)
    for module in sorted(rest, key=lambda name: (-weights.get(name, default), name)):
        index = min(range(workers), key=lambda item: (totals[item], item))
        assigned[index].append(module)
        totals[index] += weights.get(module, default)
    out = []
    for index in range(workers):
        chunks = [sorted(assigned[index])[start:start + batch]
                  for start in range(0, len(assigned[index]), batch)]
        if index == 0 and serial:
            chunks.insert(0, serial)
        out.append([chunk for chunk in chunks if chunk])
    return out


def run_batch(modules: list[str], temp_root: Path, label: str, log_dir: Path | None) -> tuple[dict[str, str], int]:
    """Failures of one test process and its test count."""
    work = Path(tempfile.mkdtemp(prefix=f'{label}-', dir=temp_root))
    env = os.environ.copy()
    env['PYTHONPATH'] = os.pathsep.join((str(ROOT / 'src'), str(TESTS)))
    env['TEMP'] = env['TMP'] = str(work)
    for name, sub in (('HENGBOT_HOME_HISTORY_DIR', 'home-history'), ('HENGBOT_RUNTIME_DIR', 'runtime')):
        (work / sub).mkdir()
        env[name] = str(work / sub)
    output = work / 'timings.json'
    command = [sys.executable, str(SCRIPTS / 'test_timing_runner.py'), '--modules', *modules,
               '--output', str(output), '--summary-output', str(work / 'summary.json'),
               '--top', '0', '--no-receipt']
    try:
        run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True,
                             encoding='utf-8', errors='replace', timeout=BATCH_TIMEOUT)
        stderr, returncode = run.stderr, run.returncode
    except subprocess.TimeoutExpired as error:
        stderr = error.stderr if isinstance(error.stderr, str) else ''
        returncode = -1
    if log_dir is not None:
        (log_dir / f'{label}.stderr.log').write_text(stderr, encoding='utf-8')
    failures = parse_failures(stderr)
    try:
        count = len(json.loads(output.read_text(encoding='utf-8'))['tests'])
    except (OSError, ValueError, KeyError):
        count = 0
        # The process died before writing its record: every module of the batch is unknown.
        if returncode != 0:
            failures.update({f'{module} (crash)': 'ERROR' for module in modules})
    return failures, count


def run_modules(modules: list[str], workers: int = MAX_WORKERS, batch: int = DEFAULT_BATCH,
                timings: Path | None = None, log_dir: Path | None = None,
                progress=None) -> tuple[dict[str, str], int]:
    workers = max(1, min(MAX_WORKERS, workers, len(modules) or 1))
    plan = lanes(modules, workers, batch, _weights(timings))
    failures: dict[str, str] = {}
    total = 0
    with tempfile.TemporaryDirectory(prefix='hengbot-known-failures-') as directory:
        temp_root = Path(directory)

        def lane(index: int):
            found: dict[str, str] = {}
            count = 0
            for number, chunk in enumerate(plan[index]):
                result, ran = run_batch(chunk, temp_root, f'lane{index + 1}-batch{number + 1:03d}', log_dir)
                found.update(result)
                count += ran
                if progress:
                    progress(f'lane {index + 1}: batch {number + 1}/{len(plan[index])}, '
                             f'{ran} tests, {len(result)} failing')
            return found, count

        with ThreadPoolExecutor(max_workers=workers) as pool:
            for found, count in pool.map(lane, range(workers)):
                failures.update(found)
                total += count
    return failures, total


# ---------------------------------------------------------------- the command
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('modules', nargs='*', help='test modules (tests.test_x, test_x or test_x.py)')
    parser.add_argument('--workers', type=int, default=MAX_WORKERS, help='lanes, at most 2')
    parser.add_argument('--batch', type=int, default=DEFAULT_BATCH, help='modules per test process')
    parser.add_argument('--timings', type=Path, help='a timing record to balance the lanes')
    parser.add_argument('--log-dir', type=Path, help='keep each test process stderr here')
    parser.add_argument('--verbose', action='store_true', help='print each batch as it ends')
    args = parser.parse_args(argv)
    modules = normalize_modules(args.modules)
    if not modules:
        parser.error('name the test modules to run')
    if args.log_dir:
        args.log_dir.mkdir(parents=True, exist_ok=True)
    progress = (lambda line: print(line, flush=True)) if args.verbose else None
    started = time.perf_counter()
    failures, total = run_modules(modules, args.workers, args.batch, args.timings, args.log_dir, progress)
    for test_id, kind in sorted(failures.items()):
        print(f'FAIL: {test_id} [{kind}]')
    kinds = list(failures.values())
    print(f'known-failures: {len(modules)} module(s), {total} test(s), '
          f'{kinds.count("FAIL")} failure(s), {kinds.count("ERROR")} error(s), '
          f'{time.perf_counter() - started:.0f}s')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
