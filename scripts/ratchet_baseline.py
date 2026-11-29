"""Per-file count ratchets for the lints whose findings are debts (counts may only go down).

2026-11-30 maintainability review (town stops recur in the same classes): rule 3 ("one question,
one answer") was broken for four town questions.  The answer functions exist, but direct
expressions remain, and each fix connected only the route that stopped.  A ratchet lint counts
those expressions per file and fails when any file's count exceeds its recorded baseline (a file
absent from the baseline has a baseline of 0).

``--write-baseline`` rewrites the baseline from the tree.  It refuses to RAISE any count unless
``--allow-increase "<reason>"`` is given; the reason is kept in the file's ``increases`` log.
Lowering a count (a fix that replaced a direct expression with the answer function) needs no
reason.  Every run prints the files with the most findings.
"""
from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path

WRITE_FLAG = '--write-baseline'
ALLOW_FLAG = '--allow-increase'
TOP = 8


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    function: str
    expression: str

    def render(self) -> str:
        return f'{self.file}:{self.line}: {self.function}: {self.expression}'


def function_names(tree) -> dict[int, str]:
    """``id(node)`` -> the qualified name of the innermost ``def`` around it (``<module>`` outside)."""
    names: dict[int, str] = {}

    def visit(node, prefix, function):
        for child in ast.iter_child_nodes(node):
            names[id(child)] = function
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f'{prefix}{child.name}'
                visit(child, name + '.', name)
            elif isinstance(child, ast.ClassDef):
                visit(child, f'{prefix}{child.name}.', function)
            else:
                visit(child, prefix, function)

    visit(tree, '', '<module>')
    return names


def short(node, limit: int = 110) -> str:
    text = ' '.join(ast.unparse(node).split())
    return text if len(text) <= limit else text[:limit - 3] + '...'


def load(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding='utf8'))


def allow_reason(argv) -> str | None:
    argv = list(argv)
    if ALLOW_FLAG not in argv:
        return None
    at = argv.index(ALLOW_FLAG)
    reason = argv[at + 1].strip() if at + 1 < len(argv) else ''
    return reason or None


def raised(counts: Counter, baseline: dict[str, int]) -> dict[str, tuple[int, int]]:
    """Files whose count exceeds the baseline: file -> (baseline, now)."""
    return {name: (baseline.get(name, 0), count) for name, count in sorted(counts.items())
            if count > baseline.get(name, 0)}


def write(path: Path, label: str, lint: str, answer: str, counts: Counter, previous: dict | None,
          reason: str | None) -> None:
    increases = list((previous or {}).get('increases', []))
    if reason:
        increases.append({'date': date.today().isoformat(), 'reason': reason})
    payload = {
        '_comment': (f'{label}: per-file counts of direct expressions that should read {answer} '
                     '(MAINTAINABILITY.md 3, 2026-11-30). A debt: counts may only go down. '
                     f'Shrink: python scripts/{lint}.py {WRITE_FLAG}; raising needs '
                     f'{ALLOW_FLAG} "<reason>".'),
        'total': sum(counts.values()),
        'counts': dict(sorted((name, count) for name, count in counts.items() if count > 0)),
        'increases': increases,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf8',
                    newline='\n')


def gate(*, label: str, lint: str, answer: str, findings: list[Finding], baseline_path: Path,
         argv=()) -> int:
    """Shared tail of a ratchet lint's ``main``: report, compare or write, return the exit code."""
    counts = Counter(finding.file for finding in findings)
    stored = load(baseline_path)
    baseline = dict((stored or {}).get('counts', {}))
    over = raised(counts, baseline)
    if WRITE_FLAG in argv:
        reason = allow_reason(argv)
        if stored is not None and over and reason is None:
            for name, (was, now) in over.items():
                print(f'{label}: refused to raise {name}: {was} -> {now}')
            print(f'{label}: --write-baseline only lowers counts; give {ALLOW_FLAG} "<reason>" '
                  'to raise one')
            return 1
        write(baseline_path, label, lint, answer, counts, stored, reason if over else None)
        print(f'{label}: wrote {sum(counts.values())} finding(s) in {len(counts)} file(s) to '
              f'{baseline_path.name}')
        return 0
    for name, (was, now) in over.items():
        print(f'{label}: {name}: {now} direct expression(s), baseline {was}; read {answer} '
              'instead (MAINTAINABILITY.md 3)')
        for finding in findings:
            if finding.file == name:
                print(f'{label}:   {finding.render()}')
    lowered = {name: (was, counts.get(name, 0)) for name, was in sorted(baseline.items())
               if counts.get(name, 0) < was}
    for name, (was, now) in lowered.items():
        print(f'{label}: {name}: {now} < baseline {was} (lower it with {WRITE_FLAG})')
    top = counts.most_common(TOP)
    if top:
        print(f'{label}: top: ' + ', '.join(f'{name} {count}' for name, count in top))
    print(f'{label}: {sum(counts.values())} finding(s) in {len(counts)} file(s), baseline '
          f'{sum(baseline.values())}; {len(over)} file(s) over')
    return 1 if over else 0
