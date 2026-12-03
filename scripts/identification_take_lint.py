#!/usr/bin/env python3
"""Every Home identification take is filed by its one owner (home_identification ``file_take``).

n1-a life-546 2026-12-03 08:20 (town:blocked:stage-deadline:home): the Home catalogue binder filed
a device's identification take with no weight question of its own, the Home weight deposit put the
device back on the same pass, and nothing remembered it: seven take-and-put-back cycles.  The
earlier takes of the same class (n1-c life-150 19:09, the Magic-Eater's *Identify* takes) had
grown their own weight check in their own module.  One owner now answers the take
(``admitted``: the pack reserve, the weight deposit's line, a take the Home got back this visit)
and records it (``note_deposits`` reads the record):

* a ``HomeErrandRequest`` with the catalogue purpose (``CATALOGUE_PURPOSE`` or its literal
  ``"identification-catalog"``) is built only in ``home_identification.py``;
* ``home_identification.file_take`` asks ``admitted`` before it files.
"""

from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
OWNER = "home_identification.py"
PURPOSE = "identification-catalog"
PURPOSE_NAME = "CATALOGUE_PURPOSE"


def _names_purpose(node: ast.AST) -> bool:
    return any(
        (isinstance(child, ast.Constant) and child.value == PURPOSE)
        or (isinstance(child, ast.Name) and child.id == PURPOSE_NAME)
        or (isinstance(child, ast.Attribute) and child.attr == PURPOSE_NAME)
        for child in ast.walk(node))


def _request_calls(tree: ast.AST):
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and ((isinstance(node.func, ast.Name) and node.func.id == "HomeErrandRequest")
                     or (isinstance(node.func, ast.Attribute)
                         and node.func.attr == "HomeErrandRequest"))):
            yield node


def analyze_source(name: str, source: str) -> list[str]:
    tree = ast.parse(source)
    findings = []
    if name != OWNER:
        for call in _request_calls(tree):
            if any(_names_purpose(arg) for arg in (*call.args, *call.keywords)):
                findings.append(f"{name}:{call.lineno}: builds an identification take outside "
                                f"{OWNER} (file it through home_identification.file_take)")
        return findings
    owner = next((node for node in tree.body
                  if isinstance(node, ast.FunctionDef) and node.name == "file_take"), None)
    if owner is None:
        return [f"{name}: file_take is missing"]
    if not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id == "admitted" for node in ast.walk(owner)):
        findings.append(f"{name}:{owner.lineno}: file_take does not ask admitted")
    return findings


def analyze_repository() -> list[str]:
    return [finding for path in sorted(POLICY_ROOT.glob("*.py"))
            for finding in analyze_source(path.name, path.read_text(encoding="utf-8"))]


def main() -> int:
    findings = analyze_repository()
    for finding in findings:
        print(f"identification-take-lint: {finding}")
    print(f"identification-take-lint: {len(findings)} violation(s)")
    return bool(findings)


if __name__ == "__main__":
    raise SystemExit(main())
