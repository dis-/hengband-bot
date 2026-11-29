#!/usr/bin/env python3
"""Ratchet: the per-visit store-attempt ledger is touched directly in fewer places, never more.

MAINTAINABILITY.md rule 3 (2026-11-30 review of the recurring town stops): "has this store been
tried this visit, and is that still true?" is answered by the latch ``_town_store_attempted``,
which belongs to the visit (``town_visit.TownVisit.store_attempted``, forwarded under its legacy
name by ``town_visit.LEGACY_NAMES``).  Its readers test it with their own ``in`` / ``not in``,
and its writers ``pop`` and ``clear`` it by hand, beside the one setter
(``_set_town_store_attempted``); a store settled on one route stays open on another.

A finding is any access of the attribute ``_town_store_attempted`` or ``store_attempted`` (read,
write, ``del``) or the string ``"_town_store_attempted"`` (``getattr``), anywhere under
``src/hengbot`` except its owner ``town_visit.py``.

usage: PYTHONPATH=src python scripts/store_attempt_ledger_lint.py [--write-baseline [--allow-increase "<reason>"]]
"""
from __future__ import annotations

import ast
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from ratchet_baseline import Finding, function_names, gate  # noqa: E402

ROOT = SCRIPTS.parent
POLICY_ROOT = ROOT / 'src' / 'hengbot'
BASELINE = SCRIPTS / 'store_attempt_ledger_lint_baseline.json'
LABEL = 'store-attempt-ledger-lint'
ANSWER = 'the store-attempt ledger of town_visit (one reader, one writer)'
OWNER = 'town_visit.py'
ATTRIBUTES = frozenset({'_town_store_attempted', 'store_attempted'})


def findings_in(source: str, filename: str) -> list[Finding]:
    if Path(filename).name == OWNER:
        return []
    tree = ast.parse(source)
    functions = function_names(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in ATTRIBUTES:
            how = {ast.Load: 'reads', ast.Store: 'writes', ast.Del: 'deletes'}[type(node.ctx)]
            found.append(Finding(filename, node.lineno, functions.get(id(node), '<module>'),
                                 f'{how} .{node.attr}'))
        elif isinstance(node, ast.Constant) and node.value in ATTRIBUTES:
            found.append(Finding(filename, node.lineno, functions.get(id(node), '<module>'),
                                 f'names {node.value!r}'))
    return sorted(found, key=lambda finding: finding.line)


def tree_findings(root: Path = POLICY_ROOT) -> list[Finding]:
    return [finding for path in sorted(root.rglob('*.py'))
            for finding in findings_in(path.read_text(encoding='utf8'),
                                       path.relative_to(root).as_posix())]


def main(argv=None, *, root: Path = POLICY_ROOT, baseline: Path = BASELINE) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return gate(label=LABEL, lint='store_attempt_ledger_lint', answer=ANSWER,
                findings=tree_findings(root), baseline_path=baseline, argv=argv)


if __name__ == '__main__':
    raise SystemExit(main())
