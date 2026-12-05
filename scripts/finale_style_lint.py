#!/usr/bin/env python3
"""The finale modules ask finale_style, never the class (melee finale design 8-(i)).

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
    return findings


def main() -> int:
    findings = lint()
    for finding in findings:
        print(finding)
    if findings:
        print(f"{len(findings)} finding(s): ask hengbot.finale_style, not the class")
        return 1
    print("finale_style_lint: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
