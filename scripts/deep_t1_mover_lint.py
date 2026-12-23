#!/usr/bin/env python3
"""Every rung that walks for a known T1, a loot/frontier fetch or the stairs asks the one verdict.

n1-b life-424 stopped twice on 2026-12-01 (03:53 Angband 77F, 05:56 66F, both loop-detected):
each time two or three rungs that move the character for a known 50F+ T1, for the items before a
*Destruction* or for the stairs answered on alternate boards, and none of them read the one
verdict of deep_t1_verdict (coordinator 2026-12-01: the class has a mechanical check).

A mover here is a function of src/hengbot that steps the character (calls ``_step_toward``, or
returns the step as a Position) on a board whose reason (an assignment to ``last_reason``) is one of ``WATCHED`` -- the approach to a
*Destruction*, the sensed T1 leave, destruction_loot's fetches, the deep stuck walk, the descent
walks, the loot walks, the oscillation breaker and the pack's choke owners (``detected:prepare-choke``,
``melee:choke``, 2026-12-04).  Each mover must either ask the verdict itself
(call one of ``READERS``) or be listed in scripts/deep_t1_movers.json with the reason it is
answered for (the ladder layer below deep_t1_verdict.key, the order of the rung above it ...).
A new mover with neither fails; a listed function that is no mover any more fails (stale).
Every step they take goes through policy_navigation ``_step_toward``, which must ask the
turn-back guard (deep_turnback ``step_key``: no second A->B->A between two movers while nothing
changes); the watched reasons are that guard's ``WATCHED_PREFIXES``.
And every function that waits on its cell (search_ban ``wait_key``, the search / hold / rest
keys) under one of these reasons must wait under a reason the loop guard holds by design
(reasons ``stationary``): a new waiting reason without its row fails (n1-c life-227 75F,
2026-12-01 08:30:22, loop-detected after 38 ``deep-t1:recall-wait``).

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
# The reasons whose walks are watched (a literal, or a module constant, resolved to its value):
# the turn-back guard's own tuple (src/hengbot/deep_turnback.py ``WATCHED_PREFIXES``), one list.
GUARD = SOURCE / "deep_turnback.py"
WATCHED_PREFIXES = next(
    ast.literal_eval(statement.value) for statement in ast.parse(GUARD.read_text(encoding="utf-8")).body
    if isinstance(statement, ast.Assign) and any(
        isinstance(target, ast.Name) and target.id == "WATCHED_PREFIXES" for target in statement.targets))
# The one walk every mover composes (scripts/step_gate_lint.py) and the guard it must ask.
WALK = (SOURCE / "policy_navigation.py", "_step_toward")
# The calls that read the one verdict (deep_t1_verdict and its readers in threat_tiers).
# ``walk_on``: the one answer to "walk on, or hold a choke here" the pack's choke owners ask
# (2026-12-04, n1-a life-546 90F: the detected choke and the stuck walk between two cells).
READERS = frozenset({"verdict", "loot_first", "committed_walk_key", "_verdict_leaves",
                     "approach_owns", "approach_committed", "oscillation_key", "walk_on",
                     # deep_teleport: the walk under the verdict (``_walk_key``, 2026-12-23).
                     "_walk_offered"})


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


# The keys that keep the character on its cell (search_ban ``wait_key``, the search / hold keys).
WAIT_CALLS = frozenset({"wait_key"})
WAIT_NAMES = frozenset({"SEARCH_KEY", "WAIT_KEY", "HOLD_KEY", "REST_KEY"})


def _waiting(node) -> bool:
    """``node`` is a waiting key: a call of ``wait_key`` or a search / hold / rest key name."""
    if isinstance(node, ast.Call):
        func = node.func
        return (func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")) in WAIT_CALLS
    return isinstance(node, ast.Name) and node.id in WAIT_NAMES


def waiters() -> dict[str, set]:
    """{module.py:function: the watched reasons it sets} of every function that keeps the
    character on its cell (calls ``wait_key`` or returns a search / hold / rest key) under a
    watched reason: each such reason must be a stationary-by-design reason of the loop guard
    (reasons ``stationary``), or the guard stops the designed wait (n1-c life-227 75F,
    2026-12-01 08:30: 38 ``deep-t1:recall-wait`` on one cell)."""
    tables = _constants()
    shared = {(module, name): value for module, own in tables.items() for name, value in own.items()}
    found = {}
    for path in sorted(SOURCE.glob("*.py")):
        table = {**shared, **{("", name): value for name, value in tables[path.stem].items()}}
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in ast.walk(tree):
            if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            # A reason set right before a ``return`` of a waiting key, in the same block.
            reasons = set()
            for block in (getattr(node, field, None) for node in ast.walk(function)
                          for field in ("body", "orelse", "finalbody")):
                if not isinstance(block, list):
                    continue
                for before, after in zip(block, block[1:]):
                    if not (isinstance(after, ast.Return) and _waiting(after.value)):
                        continue
                    if isinstance(before, ast.Assign) and any(
                            isinstance(target, ast.Attribute) and target.attr == "last_reason"
                            for target in before.targets):
                        value = _value(before.value, table)
                        if value is not None and value.startswith(WATCHED_PREFIXES):
                            reasons.add(value)
            if reasons:
                found[f"{path.name}:{function.name}"] = reasons
    return found


def guarded() -> bool:
    """policy_navigation ``_step_toward`` asks deep_turnback ``step_key``: every mover above goes
    through the turn-back guard (n1-b life-424 90F, 2026-12-01)."""
    path, name = WALK
    for function in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(function, ast.FunctionDef) and function.name == name:
            return any(isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)
                       and sub.func.attr == "step_key" and isinstance(sub.func.value, ast.Name)
                       and sub.func.value.id == "deep_turnback" for sub in ast.walk(function))
    return False


def main() -> int:
    listed = json.loads(LISTED.read_text(encoding="utf-8"))
    found = movers()
    problems = []
    if not guarded():
        problems.append(f"{WALK[0].name}:{WALK[1]}: does not ask deep_turnback.step_key, so the movers "
                        "below are not under the turn-back guard")
    for site, reads in sorted(found.items()):
        if not reads and site not in listed:
            problems.append(f"{site}: walks for a T1, a fetch, the stairs or a choke without asking "
                            "deep_t1_verdict; ask it, or list it in deep_t1_movers.json with why")
    for site in sorted(set(listed) - set(found)):
        problems.append(f"{site}: listed in deep_t1_movers.json but no longer a mover (stale)")
    for site in sorted(set(listed) & {site for site, reads in found.items() if reads}):
        problems.append(f"{site}: reads the verdict now; remove it from deep_t1_movers.json")
    sys.path.insert(0, str(ROOT / "src"))
    from hengbot import reasons  # noqa: E402 -- the loop guard's stationary table
    for site, emitted in sorted(waiters().items()):
        for reason in sorted(emitted):
            if not reasons.stationary(reason):
                problems.append(f"{site}: waits under {reason!r}, which the loop guard's stationary "
                                "table (reasons.py _stationary) does not hold: register it with its bound")
    for problem in problems:
        print(problem)
    print(f"deep_t1_mover_lint: {len(found)} mover(s), "
          f"{sum(found.values())} reading the verdict, {len(listed)} listed, {len(problems)} finding(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
