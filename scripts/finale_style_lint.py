#!/usr/bin/env python3
"""The finale modules ask finale_style, never the class (melee finale design 8-(i)); the melee
table's rows name their decisions and the unwritten battle loop plays nothing (8-(ii)).

Supervisor 2026-12-05 (stage S1 of jsonlog/n1a-melee-finale-design-1205.md): the 99F/100F
finale was the Magic-Eater's alone and every finale module asked ``class_id == 16`` on its own
(angband_finale ``magic_eater``).  A second way to fight it (melee, n1-a) is added behind one
seam, ``hengbot.finale_style.finale_style``; this lint keeps the class out of the finale modules.

It reads ``src/hengbot`` and fails on, in a finale module (``angband_finale*.py``,
``finale_*.py`` but ``finale_style.py`` itself) and in the finale functions of
``equipment_optimizer.py`` (the functions whose name has ``finale``):

- a read of ``class_id`` (an attribute or a name);
- a name or attribute that starts with ``PLAYER_CLASS_``;
- a call of ``magic_eater`` (the removed angband_finale predicate) or of a ``class_roles``
  predicate, and an import from ``class_roles``;
- a finale module that no longer exists in ``REQUIRED`` (the list the seam was written for).

And on the melee finale's table (``melee_finale_table.py``, stage S2):

- a ``*_DECISION`` tag missing from ``DECISION_OF`` or not in exactly one DECISIONS.md row;
- a ``SUPPLIES`` / ``KEPT_SUPPLIES`` row name used twice, a ``SUPPLIES`` row without a count
  for every target of ``TARGETS``, a ``KEPT_GEAR_ABILITIES`` name not in ``EQUIPMENT_ABILITIES``;
- while ``BATTLE_LOOP_IMPLEMENTED`` is False: ``BATTLE_LOOP_REASON`` not the string
  ``melee battle loop not implemented``, ``finale_style.ACTIVE_STYLES`` naming ``MELEE``, or
  melee_finale's ``readiness`` / ``ready`` not reading ``BATTLE_LOOP_IMPLEMENTED`` (the
  readiness is never ready and the 95F cap stays until stage S4 writes the loop);
- the loop's registration (stage S4, ``BATTLE_LOOP`` = ``"<module>.<function>"``): missing while
  ``BATTLE_LOOP_IMPLEMENTED`` is True or ``ACTIVE_STYLES`` names ``MELEE``, naming a module or a
  top-level function that does not exist, or the function not called from
  ``angband_finale_battle.key`` (the one seam the device battle hands the melee board over at).

    python scripts/finale_style_lint.py      # exit 1 on a finding
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"

SEAM = "finale_style.py"
# The finale modules the seam was written for (the design's 8 「今のコードの分かれ目」).
REQUIRED = ("angband_finale.py", "angband_finale_battle.py", "finale_prep.py", "finale_hold.py",
            "finale_descent.py", "finale_bm_tour.py", "finale_teleport_tour.py",
            "finale_recharge_food.py")
OPTIMIZER = "equipment_optimizer.py"
CLASS_CALLS = {"magic_eater"}
TABLE = "melee_finale_table.py"
READINESS = "melee_finale.py"
DECISIONS = ROOT / "DECISIONS.md"
BATTLE_LOOP_REASON = "melee battle loop not implemented"
DISPATCHER = ("angband_finale_battle.py", "key")


def finale_modules() -> list[Path]:
    paths = set(POLICY_ROOT.glob("angband_finale*.py")) | set(POLICY_ROOT.glob("finale_*.py"))
    return sorted(path for path in paths if path.name != SEAM)


def _class_roles_predicates() -> set[str]:
    tree = ast.parse((POLICY_ROOT / "class_roles.py").read_text(encoding="utf-8"))
    return {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def _findings(nodes, where: str, predicates: set[str]) -> list[str]:
    findings = []
    for node in nodes:
        line = getattr(node, "lineno", "?")
        if isinstance(node, ast.Attribute):
            if node.attr == "class_id":
                findings.append(f"{where}:{line}: reads class_id")
            elif node.attr.startswith("PLAYER_CLASS_"):
                findings.append(f"{where}:{line}: names {node.attr}")
            elif isinstance(node.value, ast.Name) and node.value.id == "class_roles":
                findings.append(f"{where}:{line}: asks class_roles.{node.attr}")
        elif isinstance(node, ast.Name):
            if node.id == "class_id":
                findings.append(f"{where}:{line}: reads class_id")
            elif node.id.startswith("PLAYER_CLASS_"):
                findings.append(f"{where}:{line}: names {node.id}")
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name in CLASS_CALLS or (isinstance(func, ast.Name) and name in predicates):
                findings.append(f"{where}:{line}: calls {name}")
        elif isinstance(node, ast.ImportFrom) and (node.module or "").endswith("class_roles"):
            findings.append(f"{where}:{line}: imports from class_roles")
        elif isinstance(node, ast.keyword) and node.arg == "class_id":
            findings.append(f"{where}:{line}: passes class_id")
    return findings


def _constants(tree) -> dict:
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    try:
                        values[target.id] = ast.literal_eval(node.value)
                    except ValueError:
                        values[target.id] = node.value
                elif isinstance(target, ast.Tuple):
                    try:
                        unpacked = ast.literal_eval(node.value)
                    except ValueError:
                        continue
                    for element, value in zip(target.elts, unpacked):
                        values[getattr(element, "id", "")] = value
    return values


def _resolve(node, values):
    """A literal of the table where names of the table's constants are replaced by their values."""
    if isinstance(node, ast.Name):
        return values.get(node.id)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_resolve(element, values) for element in node.elts)
    if isinstance(node, ast.Dict):
        return {_resolve(key, values): _resolve(value, values)
                for key, value in zip(node.keys, node.values)}
    return node


def _melee_active() -> bool:
    seam = ast.parse((POLICY_ROOT / SEAM).read_text(encoding="utf-8"))
    return any(isinstance(node, ast.Assign)
               and any(getattr(t, "id", "") == "ACTIVE_STYLES" for t in node.targets)
               and any(isinstance(n, ast.Name) and n.id == "MELEE" for n in ast.walk(node.value))
               for node in seam.body)


def loop_findings(values) -> list[str]:
    """The battle loop's registration (stage S4): written, existing and dispatched."""
    entry = values.get("BATTLE_LOOP")
    required = values.get("BATTLE_LOOP_IMPLEMENTED") is True or _melee_active()
    if not isinstance(entry, str):
        return [f"{TABLE}: BATTLE_LOOP is not registered while the melee loop is played"] if required else []
    module, _, function = entry.rpartition(".")
    path = POLICY_ROOT / f"{module}.py"
    if not module or not path.exists():
        return [f"{TABLE}: BATTLE_LOOP names {entry!r}: no module {module}.py"]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    if not any(isinstance(node, ast.FunctionDef) and node.name == function for node in tree.body):
        return [f"{TABLE}: BATTLE_LOOP names {entry!r}: no function {function} in {module}.py"]
    dispatcher = ast.parse((POLICY_ROOT / DISPATCHER[0]).read_text(encoding="utf-8"))
    key = next((node for node in dispatcher.body
                if isinstance(node, ast.FunctionDef) and node.name == DISPATCHER[1]), None)
    called = key is not None and any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == function
        and isinstance(n.func.value, ast.Name) and n.func.value.id == module
        for n in ast.walk(key))
    if not called:
        return [f"{DISPATCHER[0]}: {DISPATCHER[1]} does not call {entry} (BATTLE_LOOP)"]
    return []


def table_findings() -> list[str]:
    """The melee table's 8-(ii) rows (stage S2)."""
    path = POLICY_ROOT / TABLE
    if not path.exists():
        return []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    values = _constants(tree)
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if not isinstance(values.get(node.targets[0].id), (str, int, tuple, dict, bool)):
                values[node.targets[0].id] = _resolve(node.value, values)
    findings = []
    decisions = DECISIONS.read_text(encoding="utf-8").splitlines()
    tags = {name: value for name, value in values.items() if name.endswith("_DECISION")}
    named = set((values.get("DECISION_OF") or {}).values())
    for name, tag in sorted(tags.items()):
        if tag not in named:
            findings.append(f"{TABLE}: {name} is not in DECISION_OF")
        rows = sum(1 for line in decisions if line.startswith("|") and tag in line)
        if rows != 1:
            findings.append(f"{TABLE}: {tag} is in {rows} DECISIONS.md row(s), not 1")
    for tag in sorted(named - set(tags.values())):
        findings.append(f"{TABLE}: DECISION_OF names {tag}, no *_DECISION constant")
    targets = set(values.get("TARGETS") or ())
    for table in ("SUPPLIES", "KEPT_SUPPLIES"):
        rows = [row[0] for row in values.get(table) or ()]
        for name in sorted({name for name in rows if rows.count(name) > 1}):
            findings.append(f"{TABLE}: {table} names {name} twice")
    for name, _kind, counts in values.get("SUPPLIES") or ():
        if set(counts) != targets:
            findings.append(f"{TABLE}: SUPPLIES {name} counts {sorted(counts)}, not {sorted(targets)}")
    abilities = {row[0] for row in values.get("EQUIPMENT_ABILITIES") or ()}
    for name in values.get("KEPT_GEAR_ABILITIES") or ():
        if name not in abilities:
            findings.append(f"{TABLE}: KEPT_GEAR_ABILITIES {name} is not an equipment gate")
    findings.extend(loop_findings(values))
    if values.get("BATTLE_LOOP_IMPLEMENTED") is not True:
        if values.get("BATTLE_LOOP_REASON") != BATTLE_LOOP_REASON:
            findings.append(f"{TABLE}: BATTLE_LOOP_REASON is not {BATTLE_LOOP_REASON!r}")
        seam = ast.parse((POLICY_ROOT / SEAM).read_text(encoding="utf-8"))
        for node in seam.body:
            if (isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "ACTIVE_STYLES"
                                                      for t in node.targets)
                    and any(isinstance(n, ast.Name) and n.id == "MELEE"
                            for n in ast.walk(node.value))):
                findings.append(f"{SEAM}: ACTIVE_STYLES names MELEE while the battle loop is not written")
        readiness = ast.parse((POLICY_ROOT / READINESS).read_text(encoding="utf-8"))
        functions = {node.name: node for node in readiness.body if isinstance(node, ast.FunctionDef)}
        for name in ("readiness", "ready"):
            function = functions.get(name)
            reads = function is not None and any(
                isinstance(n, ast.Attribute) and n.attr == "BATTLE_LOOP_IMPLEMENTED"
                or isinstance(n, ast.Constant) and n.value == "battle_loop"
                for n in ast.walk(function))
            if not reads:
                findings.append(f"{READINESS}: {name} does not read the battle loop's row")
    return findings


def lint() -> list[str]:
    predicates = _class_roles_predicates()
    findings = []
    names = {path.name for path in finale_modules()}
    findings.extend(f"{name}: a finale module of the seam is gone (update REQUIRED)"
                    for name in REQUIRED if name not in names)
    for path in finale_modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        findings.extend(_findings(ast.walk(tree), path.name, predicates))
    tree = ast.parse((POLICY_ROOT / OPTIMIZER).read_text(encoding="utf-8"))
    for function in tree.body:
        if isinstance(function, ast.FunctionDef) and "finale" in function.name:
            findings.extend(_findings(ast.walk(function), f"{OPTIMIZER}:{function.name}",
                                      predicates))
    findings.extend(table_findings())
    return findings


def main() -> int:
    findings = lint()
    for finding in findings:
        print(finding)
    if findings:
        print(f"{len(findings)} finding(s): ask hengbot.finale_style, not the class; tie the "
              "melee table's rows to DECISIONS.md; keep the melee finale unplayed until its loop")
        return 1
    print("finale_style_lint: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
