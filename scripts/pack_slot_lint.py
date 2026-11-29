#!/usr/bin/env python3
"""Ratchet: "does this purchase / Home take fit the pack?" has one answer, ``town_pack_budget``.

MAINTAINABILITY.md rule 3 (2026-11-30 review of the recurring town stops): the town asks the
pack question through ``town_pack_budget.purchase_fits`` / ``home_take_fits`` (the terminal
reserve, the food and reserve-swap exceptions), but town modules still count free slots by hand
against their own constants.

A finding, in a town module (``TOWN_MODULES``), outside ``town_pack_budget.py``, is the outermost
of:

* ``PACK_CAPACITY - len(...)`` (free-slot arithmetic);
* a comparison of ``len(... inventory ...)`` with ``PACK_CAPACITY``;
* a comparison whose operands name ``MIN_FREE_PACK_SLOTS`` or ``HOME_BATCH_RESERVED_SLOTS``.

The town modules are the fallback pattern (``town_work_sites.json`` lists 309 modules, a
conservative census of anything that may run in town, too wide for "the town asks"):
``policy.py``, ``policy_{town,shop,home,instore,supply,fundraising}.py`` and ``town_*.py``.

usage: PYTHONPATH=src python scripts/pack_slot_lint.py [--write-baseline [--allow-increase "<reason>"]]
"""
from __future__ import annotations

import ast
from pathlib import Path
import re
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from ratchet_baseline import Finding, function_names, gate, short  # noqa: E402

ROOT = SCRIPTS.parent
POLICY_ROOT = ROOT / 'src' / 'hengbot'
BASELINE = SCRIPTS / 'pack_slot_lint_baseline.json'
LABEL = 'pack-slot-lint'
ANSWER = 'town_pack_budget.purchase_fits / home_take_fits'
OWNER = 'town_pack_budget.py'
TOWN_MODULES = re.compile(
    r'^(policy|policy_(town|shop|home|instore|supply|fundraising)|town_[a-z0-9_]+)\.py$')
CAPACITY = 'PACK_CAPACITY'
RESERVES = frozenset({'MIN_FREE_PACK_SLOTS', 'HOME_BATCH_RESERVED_SLOTS'})


def _ident(node) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _mentions(node, names) -> bool:
    return any(_ident(sub) in names for sub in ast.walk(node))


def _inventory_len(node) -> bool:
    return any(isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == 'len'
               and any('inventory' in (_ident(arg) or '') for a in sub.args for arg in ast.walk(a))
               for sub in ast.walk(node))


def _has_len(node) -> bool:
    return any(isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == 'len'
               for sub in ast.walk(node))


def is_slot_arithmetic(node: ast.AST) -> bool:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub):
        return _mentions(node.left, {CAPACITY}) and _has_len(node.right)
    if isinstance(node, ast.Compare):
        operands = (node.left, *node.comparators)
        if any(_mentions(operand, RESERVES) for operand in operands):
            return True
        return (any(_inventory_len(operand) for operand in operands)
                and any(_mentions(operand, {CAPACITY}) for operand in operands))
    return False


def is_town_module(filename: str) -> bool:
    name = Path(filename).name
    return name != OWNER and '/' not in filename and bool(TOWN_MODULES.match(name))


def findings_in(source: str, filename: str) -> list[Finding]:
    if not is_town_module(filename):
        return []
    tree = ast.parse(source)
    functions = function_names(tree)
    found: list[Finding] = []

    def visit(node):
        for child in ast.iter_child_nodes(node):
            if is_slot_arithmetic(child):
                found.append(Finding(filename, child.lineno, functions.get(id(child), '<module>'),
                                     short(child)))
            else:
                visit(child)

    visit(tree)
    return found


def tree_findings(root: Path = POLICY_ROOT) -> list[Finding]:
    return [finding for path in sorted(root.glob('*.py'))
            for finding in findings_in(path.read_text(encoding='utf8'), path.name)]


def main(argv=None, *, root: Path = POLICY_ROOT, baseline: Path = BASELINE) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return gate(label=LABEL, lint='pack_slot_lint', answer=ANSWER,
                findings=tree_findings(root), baseline_path=baseline, argv=argv)


if __name__ == '__main__':
    raise SystemExit(main())
