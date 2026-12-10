"""AST census of direction keys escaping the step gate and raw warning reads.

This is a structural ratchet, not a control-flow proof. Track direction keys
through local assignments to returns/offers conservatively, including wrappers
and tails. Only explicit non-movement command prefixes, missile suffixes and
the melee lint's existing sites are excluded. No other call to _step_toward in
the same function can authorize a raw direction key.  The gate itself must ask
each pre-step gate of ``PRE_STEP_GATES`` (the 50F+ trap detection among them).
"""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

import melee_site_lint as melee_lint

POLICY_ROOT = Path(__file__).resolve().parents[1] / "src" / "hengbot"
GATE = ("policy_navigation.py", "_step_toward")

# Counts are per composing call, not per return/offer of the same key.
MOVEMENT_BYPASSES = {
    ("policy.py", "_town_holder_wait_key"): (2, "Entrance/store resume fallbacks check confirms only; offer bare steps."),
    ("policy.py", "_break_livelock"): (1, "Breakout selection and confirm check precede a bare replacement key."),
    ("policy_fundraising.py", "_mining_tunnel_key"): (1, "Unmarked non-enterable wall receives a bare mark-bump key."),
    # Baselined 2026-12-10 (the lint had no __main__, so these joined unseen).  Surface edge walks
    # (wilderness_exit.edge_step_open) deliberately try unseen ground and a levitated mountain; the
    # gate would tunnel a known mountain (can_dig, not enterable) and runs dungeon-only guards.
    ("policy_supply.py", "_wilderness_edge_key"): (2, "Wilderness ambush: border step and unseen/levitated edge heading the gate would tunnel or refuse."),
    ("zul_trip.py", "ambush_key"): (1, "Zul trip ambush: the border step that changes the wilderness tile (movement-execution.cpp)."),
    ("zul_trip.py", "_edge_heading_key"): (1, "Zul trip ambush: edge heading over unseen ground, same answer as _wilderness_edge_key."),
}
WARNING_READ_BYPASSES = {
    ("policy_navigation.py", "_step_toward"): (1, "After predicate refusal, membership selects the sanctioned forced walk."),
    ("policy_navigation.py", "_explore_step"): (1, "Exploration merges the latch into avoidance even when supplies are exhausted."),
    ("walk_vetoes.py", "explore"): (1, "The explore's avoided set (moved out of _explore_step by 31900ea18d) holds every latched cell."),
    ("t1_spell_range.py", "refresh_zone"): (1, "T1 zone cleanup keeps latched warning cells in the shared avoid set."),
    ("warning_cell_record.py", "_carried"): (1, "Restart record serialises the latched cells; no step is chosen from it."),
    ("policy_combat.py", "_refresh_paralyzer_avoidance"): (1, "Paralyzer-ring cleanup preserves latched warning avoidance."),
    ("policy_supply.py", "_unseen_reverse_choke_step"): (1, "The refused set of the first-step and BFS filters holds every latched cell unconditionally (b3817ca1ca)."),
    ("policy_town.py", "_town_entrance_step_off_key"): (1, "Entrance exit candidates exclude every latched cell unconditionally."),
}
WARNING_OWNERS = {
    ("policy_navigation.py", "_warning_step_refused"): 1,
    ("policy_helpers.py", "_latch_warning_refusal"): 1,
    ("policy_helpers.py", "_release_warning_refusal"): 1,
    ("policy_observation.py", "_observe"): 1,
    ("policy_observation.py", "_refresh_warning_avoidance"): 1,
}
# The pre-step gates the one walk asks (module, function): a walk composed past them is a raw key
# above.  deep_detection_rod.step_key: no 50F+ step out of the trap-detected area while a detection
# can be used now (n1-c life-227 89F 2026-12-01 11:27: the deep_t1_verdict LEAVE walk took 103
# steps onto undetected cells, the last onto a hidden curse trap, its detections unused).
PRE_STEP_GATES = (
    ("deep_fall_guard", "step_refused"),
    ("deep_detection_rod", "step_key"),
)
COMMAND_PREFIXES = {
    "OPEN_KEY", "CHEST_OPEN_KEY", "CHEST_DISARM_KEY", "TUNNEL_KEY", "ALTER_KEY",
}


def _function(node: ast.AST, parents: dict) -> ast.AST | None:
    while node in parents:
        node = parents[node]
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return node
    return None


def _command_prefix(node: ast.AST) -> bool:
    return isinstance(node, ast.Name) and node.id in COMMAND_PREFIXES


def _carries_key(node: ast.AST, origin: ast.Call, aliases: set[str]) -> bool:
    if node is origin or isinstance(node, ast.Name) and node.id in aliases:
        return True
    if isinstance(node, (ast.Compare, ast.UnaryOp)):
        return False  # a direction comparison is not an emitted movement
    if isinstance(node, ast.keyword) and node.arg == "suffix":
        return False
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and _command_prefix(node.left):
        return False
    return any(_carries_key(child, origin, aliases) for child in ast.iter_child_nodes(node))


def _emitted(origin: ast.Call, function: ast.AST, parents: dict) -> bool:
    # Restrict propagation to this function; nested producers have their own scope.
    nodes = [node for node in ast.walk(function) if _function(node, parents) is function]
    aliases: set[str] = set()
    assignments = [node for node in nodes if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr))]
    while True:
        before = aliases.copy()
        for assignment in assignments:
            if assignment.value is not None and _carries_key(assignment.value, origin, aliases):
                targets = assignment.targets if isinstance(assignment, ast.Assign) else [assignment.target]
                aliases.update(target.id for target in targets if isinstance(target, ast.Name))
        if aliases == before:
            break
    for node in nodes:
        if isinstance(node, ast.Return) and node.value is not None and _carries_key(node.value, origin, aliases):
            return True
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "_offer_execution" and node.args
                and _carries_key(node.args[0], origin, aliases)):
            return True
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "_offer_execution"
                and any(kw.arg == "key" and _carries_key(kw.value, origin, aliases) for kw in node.keywords)):
            return True
    return False


def scan_source(source: str, filename: str = "<source>") -> tuple[list[tuple], list[tuple]]:
    """Return (movement composing sites, warning reads) as (file, function, line)."""
    tree = ast.parse(source)
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    movement, reads = [], []
    for node in ast.walk(tree):
        function = _function(node, parents)
        name = getattr(function, "name", "<module>")
        if (isinstance(node, ast.Attribute) and node.attr == "_warning_refused_cells"
                and isinstance(node.ctx, ast.Load)):
            reads.append((filename, name, node.lineno))
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "_direction_key"):
            continue
        # Share the exact melee classification, including ALTER_KEY and suffix=.
        if melee_lint._is_site(node, parents):
            continue
        if function is None or _emitted(node, function, parents):
            movement.append((filename, name, node.lineno))
    return movement, reads


def census_findings(sites: list[tuple], expected: dict) -> list[str]:
    actual = Counter(site[:2] for site in sites)
    return [f"{file}:{function}: expected {expected.get((file, function), 0)}, found {actual[(file, function)]}"
            for file, function in sorted(actual.keys() | expected.keys())
            if actual[(file, function)] != expected.get((file, function), 0)]


def missing_pre_step_gates(source: str) -> list[str]:
    """The ``PRE_STEP_GATES`` the gate function (``GATE``) of ``source`` does not call."""
    asked = set()
    for function in ast.walk(ast.parse(source)):
        if not (isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
                and function.name == GATE[1]):
            continue
        asked |= {(node.func.value.id, node.func.attr) for node in ast.walk(function)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and isinstance(node.func.value, ast.Name)}
    return [f"{GATE[0]}:{GATE[1]}: does not ask {module}.{name}"
            for module, name in PRE_STEP_GATES if (module, name) not in asked]


def analyze_repository(root: Path = POLICY_ROOT) -> tuple[int, int, list[str]]:
    movement, reads = [], []
    gate_findings = missing_pre_step_gates((root / GATE[0]).read_text(encoding="utf-8"))
    for path in sorted(root.rglob("*.py")):
        steps, raw_reads = scan_source(path.read_text(encoding="utf-8"), path.relative_to(root).as_posix())
        movement.extend(steps)
        reads.extend(raw_reads)
    expected_steps = {name: count for name, (count, _) in MOVEMENT_BYPASSES.items()}
    expected_reads = {name: count for name, (count, _) in WARNING_READ_BYPASSES.items()}
    return len(movement), len(reads), (
        gate_findings
        + census_findings(movement, {GATE: 1, **expected_steps})
        + census_findings(reads, {**WARNING_OWNERS, **expected_reads})
    )


def main() -> int:
    steps, reads, findings = analyze_repository()
    for finding in findings:
        print(f"step-gate-lint: {finding}")
    print(f"step-gate-lint: {steps} movement site(s), {reads} warning read(s), {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
