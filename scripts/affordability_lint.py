#!/usr/bin/env python3
"""Ratchet: "does the purse pay this ware?" has one answer, ``item_reservation.purchase_funded``.

MAINTAINABILITY.md rule 3 (2026-11-30 review of the recurring town stops): the answer function
exists (n1-b life-424, 2026-11-29: the buy order named a Word of Recall the purse could not pay
once the Outpost fare was kept, and the town plan walked 547 times), but direct comparisons of a
price with the gold remain, each with its own reserve or none.

A finding is a comparison (``<``, ``<=``, ``>``, ``>=``, chained or not) whose operands mention
both a price (an identifier or a ``["..."]`` key containing ``price`` or ``cost``: ``item.price``,
``price * quantity``, ``recharge_cost(...)``) and the player's gold (an identifier ``gold``:
``snapshot.player.gold``, a local ``gold``), anywhere under ``src/hengbot`` except
``item_reservation.py``.  A comparison nested in another counts once, as the inner one.

usage: PYTHONPATH=src python scripts/affordability_lint.py [--write-baseline [--allow-increase "<reason>"]]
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
BASELINE = SCRIPTS / 'affordability_lint_baseline.json'
LABEL = 'affordability-lint'
ANSWER = 'item_reservation.purchase_funded'
OWNER = 'item_reservation.py'
_PRICE = re.compile(r'price|cost', re.I)
_ORDERING = (ast.Lt, ast.LtE, ast.Gt, ast.GtE)


def _names(node):
    """Identifiers and string keys in ``node``, not descending into a nested comparison."""
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, ast.Name):
            yield current.id
        elif isinstance(current, ast.Attribute):
            yield current.attr
        elif isinstance(current, ast.Subscript) and isinstance(current.slice, ast.Constant) \
                and isinstance(current.slice.value, str):
            yield current.slice.value
        for child in ast.iter_child_nodes(current):
            if not isinstance(child, ast.Compare):
                stack.append(child)


def is_affordability(node: ast.AST) -> bool:
    if not isinstance(node, ast.Compare) or not any(isinstance(op, _ORDERING) for op in node.ops):
        return False
    names = [name for operand in (node.left, *node.comparators) for name in _names(operand)]
    return any(_PRICE.search(name) for name in names) and 'gold' in names


def findings_in(source: str, filename: str) -> list[Finding]:
    if Path(filename).name == OWNER:
        return []
    tree = ast.parse(source)
    functions = function_names(tree)
    return [Finding(filename, node.lineno, functions.get(id(node), '<module>'), short(node))
            for node in ast.walk(tree) if is_affordability(node)]


def tree_findings(root: Path = POLICY_ROOT) -> list[Finding]:
    return [finding for path in sorted(root.rglob('*.py'))
            for finding in findings_in(path.read_text(encoding='utf8'),
                                       path.relative_to(root).as_posix())]


def main(argv=None, *, root: Path = POLICY_ROOT, baseline: Path = BASELINE) -> int:
    argv = sys.argv[1:] if argv is None else argv
    return gate(label=LABEL, lint='affordability_lint', answer=ANSWER,
                findings=tree_findings(root), baseline_path=baseline, argv=argv)


if __name__ == '__main__':
    raise SystemExit(main())
