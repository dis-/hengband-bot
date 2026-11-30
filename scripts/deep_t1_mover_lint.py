#!/usr/bin/env python3
"""Every rung that walks for a known T1, a loot/frontier fetch or the stairs asks the one verdict.

n1-b life-424 stopped twice on 2026-12-01 (03:53 Angband 77F, 05:56 66F, both loop-detected):
each time two or three rungs that move the character for a known 50F+ T1, for the items before a
*Destruction* or for the stairs answered on alternate boards, and none of them read the one
verdict of deep_t1_verdict (coordinator 2026-12-01: the class has a mechanical check).

A mover here is a function of src/hengbot that steps the character (calls ``_step_toward``, or
returns the step as a Position) on a board whose reason (an assignment to ``last_reason``) is one of ``WATCHED`` -- the approach to a
*Destruction*, the sensed T1 leave, destruction_loot's fetches, the deep stuck walk, the descent
walks, the loot walks and the oscillation breaker.  Each mover must either ask the verdict itself
(call one of ``READERS``) or be listed in scripts/deep_t1_movers.json with the reason it is
answered for (the ladder layer below deep_t1_verdict.key, the order of the rung above it ...).
A new mover with neither fails; a listed function that is no mover any more fails (stale).

    python scripts/deep_t1_mover_lint.py
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "hengbot"
LISTED = Path(__file__).with_name("deep_t1_movers.json")
# The reasons whose walks are watched (a literal, or a module constant, resolved to its value).
WATCHED_PREFIXES = ("sensed-t1:", "destruction-loot:", "stuck:deep", "seek-downstairs",
                    "approach-descent", "nav:break-oscillation", "seek-loot", "deep-t1:")
# The calls that read the one verdict (deep_t1_verdict and its readers in threat_tiers).
READERS = frozenset({"verdict", "loot_first", "committed_walk_key", "_verdict_leaves",
                     "approach_owns", "approach_committed", "oscillation_key"})


def _value(node, table):
    """The string ``node`` stands for (a literal, a constant of ``table`` -- this module's, or
    another module's as ``module.NAME`` -- or a ``+`` of those), else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return table.get(("", node.id))
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return table.get((node.value.id, node.attr))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _value(node.left, table), _value(node.right, table)
        return None if left is None or right is None else left + right
    if isinstance(node, ast.JoinedStr):
        head = node.values[0] if node.values else None
        return _value(head, table) if isinstance(head, ast.Constant) else None
    return None


def _watched(node, table) -> bool:
    return any((value := _value(sub, table)) is not None and value.startswith(WATCHED_PREFIXES)
               for sub in ast.walk(node))


def _constants() -> dict:
    """{(module or "", NAME): value} of every module-level string constant of src/hengbot (each
    module's own under ("", NAME) when read for it, see ``movers``)."""
    tables = {}
    for path in sorted(SOURCE.glob("*.py")):
        own = {}
        for statement in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1                     and isinstance(statement.targets[0], ast.Name):
                value = _value(statement.value, {("", k): v for k, v in own.items()})
                if value is not None:
                    own[statement.targets[0].id] = value
        tables[path.stem] = own
    return tables


def _calls(function, names) -> bool:
    for sub in ast.walk(function):
        if isinstance(sub, ast.Call):
            func = sub.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if name in names:
                return True
    return False


def _returns_step(function) -> bool:
    """The function is annotated to return a Position (a step the caller walks)."""
    annotation = function.returns
    return annotation is not None and "Position" in ast.unparse(annotation)


def movers() -> dict[str, bool]:
    """{module.py:function: reads the verdict} of every mover (the module docstring)."""
    tables = _constants()
    shared = {(module, name): value for module, own in tables.items() for name, value in own.items()}
    found = {}
    for path in sorted(SOURCE.glob("*.py")):
        table = {**shared, **{("", name): value for name, value in tables[path.stem].items()}}
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            # It steps (``_step_toward``) or hands a step to the ladder that steps (a returned
            # Position, as policy_navigation ``_descent_step``).
            if not (_calls(function, {"_step_toward"}) or _returns_step(function)):
                continue
            # A reason assigned to ``last_reason`` directly, or through a local name the function
            # gives a watched value (``reason = FRONTIER_REASON``).
            locals_watched = {target.id for sub in ast.walk(function) if isinstance(sub, ast.Assign)
                              and _watched(sub.value, table)
                              for target in sub.targets if isinstance(target, ast.Name)}
            watched = any(
                isinstance(sub, ast.Assign) and any(
                    isinstance(target, ast.Attribute) and target.attr == "last_reason"
                    for target in sub.targets)
                and (_watched(sub.value, table) or any(
                    isinstance(name, ast.Name) and name.id in locals_watched
                    for name in ast.walk(sub.value)))
                for sub in ast.walk(function))
            if watched:
                found[f"{path.name}:{function.name}"] = _calls(function, READERS)
    return found


def main() -> int:
    listed = json.loads(LISTED.read_text(encoding="utf-8"))
    found = movers()
    problems = []
    for site, reads in sorted(found.items()):
        if not reads and site not in listed:
            problems.append(f"{site}: walks for a T1, a fetch or the stairs without asking "
                            "deep_t1_verdict; ask it, or list it in deep_t1_movers.json with why")
    for site in sorted(set(listed) - set(found)):
        problems.append(f"{site}: listed in deep_t1_movers.json but no longer a mover (stale)")
    for site in sorted(set(listed) & {site for site, reads in found.items() if reads}):
        problems.append(f"{site}: reads the verdict now; remove it from deep_t1_movers.json")
    for problem in problems:
        print(problem)
    print(f"deep_t1_mover_lint: {len(found)} mover(s), "
          f"{sum(found.values())} reading the verdict, {len(listed)} listed, {len(problems)} finding(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
