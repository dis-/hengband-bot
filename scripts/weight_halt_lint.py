#!/usr/bin/env python3
"""Every weight-caused town halt is named in ``overweight_departure`` (review 2026-11-30).

Six town stops in three days (2fd370ac32, 1a3ecaa31d, e870d5e3c9, 137f43deac, 580af1ccb6,
24091cc3af) were a route that halted for the weight without passing the weight's one answer.  The
halts are now named by ``overweight_departure.name_halt`` and raised by ``halt_or_relief``, and
``_town_blocked_key`` asks ``overweight_departure.blocked_relief`` before it names a stop.  This
rejects an assignment of a halt reason that mentions the weight anywhere else:

* the target is a halt slot (``<x>._town_blocked_reason``, ``<x>.last_reason``, a plain
  ``blocked_reason`` / ``halt_reason`` local);
* the value mentions the weight: a string containing ``weight``, a name or attribute whose
  identifier contains ``weight`` (a constant such as ``OVERWEIGHT_HOME_UNREACHABLE`` or
  ``overweight_departure.X``), or a module constant of the same file whose string does.  A
  ``last_reason`` counts only a string of a ``blocked`` reason (``home:weight-overload-deposit``
  is progress, and its condition reads ``_inventory_overweight``).

``BASELINE`` lists the sites left for a follow-up, ``<file>:<function>`` with their count; a site
that is gone is reported so the entry is removed.
"""

from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
# The module that names and raises the weight halts.
CONTAINER = "overweight_departure.py"
# Attribute slots and local names a halt reason is assigned to.
SLOT_ATTRIBUTES = frozenset({"_town_blocked_reason", "last_reason"})
SLOT_NAMES = frozenset({"blocked_reason", "halt_reason"})
MARK = "weight"
# Sites left for a follow-up: "<file>:<function>" -> the number of assignments allowed there.
BASELINE = {
    # town_terminal is owned by another task (2026-11-30): Home's spent route names its stop after
    # asking relief_spent_key itself; the follow-up routes it through halt_or_relief.
    "town_terminal.py:overweight_home_key": 1,
}


def _module_strings(tree: ast.Module) -> dict[str, str]:
    """The file's module-level string constants."""
    strings = {}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    strings[target.id] = node.value.value
    return strings


def _mentions_weight(value: ast.AST, strings: dict[str, str], *, last_reason: bool) -> bool:
    for node in ast.walk(value):
        text = None
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        elif isinstance(node, ast.Name):
            if MARK in node.id.lower() and not last_reason:
                return True
            text = strings.get(node.id)
        elif isinstance(node, ast.Attribute) and MARK in node.attr.lower() and not last_reason:
            return True
        if text and MARK in text.lower() and (not last_reason or "blocked" in text):
            return True
    return False


def _target_slot(target: ast.AST) -> str | None:
    if isinstance(target, ast.Attribute) and target.attr in SLOT_ATTRIBUTES:
        return target.attr
    if isinstance(target, ast.Name) and target.id in SLOT_NAMES:
        return target.id
    return None


def sites(source: str, filename: str = "mutant.py") -> list[tuple[str, int]]:
    """(``<file>:<function>``, line) of every weight halt assigned outside ``CONTAINER``."""
    if filename == CONTAINER:
        return []
    tree = ast.parse(source)
    strings = _module_strings(tree)
    found = []

    def visit(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = function
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = child.name
            if isinstance(child, (ast.Assign, ast.AnnAssign)) and child.value is not None:
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                for target in targets:
                    slot = _target_slot(target)
                    if slot and _mentions_weight(child.value, strings,
                                                 last_reason=slot == "last_reason"):
                        found.append((f"{filename}:{function}", child.lineno))
            visit(child, name)

    visit(tree, "<module>")
    return found


def findings(root: Path = POLICY_ROOT, baseline: dict[str, int] | None = None) -> list[str]:
    baseline = BASELINE if baseline is None else baseline
    counted: dict[str, list[int]] = {}
    for path in sorted(root.rglob("*.py")):
        for site, line in sites(path.read_text(encoding="utf-8"), path.name):
            counted.setdefault(site, []).append(line)
    out = []
    for site, lines in sorted(counted.items()):
        allowed = baseline.get(site, 0)
        if len(lines) > allowed:
            out.append(f"{site}: line {lines[allowed]}: assigns a weight halt; name it with "
                       f"overweight_departure.name_halt / halt_or_relief")
    for site, allowed in sorted(baseline.items()):
        if len(counted.get(site, ())) < allowed:
            out.append(f"{site}: baseline allows {allowed}, found {len(counted.get(site, ()))}; "
                       f"shrink BASELINE")
    return out


def main() -> int:
    found = findings()
    for finding in found:
        print(f"weight-halt-lint: {finding}")
    print(f"weight-halt-lint: {len(found)} violation(s)")
    return bool(found)


if __name__ == "__main__":
    raise SystemExit(main())
