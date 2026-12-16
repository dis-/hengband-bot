#!/usr/bin/env python3
"""A board's message lines are read exactly through hengbot.game_messages only.

The game appends 「 <xN>」 to a line printed right after the same line (display-messages.cpp
message_add / message_str).  n1-a life-550 (2026-12-16): destruction_use asked
``message in FLASH``, so the second *Destruction* flash in a row (「燃えるような閃光が発生した！
<x2>」, 22 of 75 flashes) was not read; the destroyed circle stayed on the map as ground to
explore and the deleted monsters stayed remembered.  ``game_messages.shows`` /
``line_text`` / ``repeats`` are the one reader of the mark.

This lint reads ``src/hengbot`` (game_messages.py apart) and fails on:

* a string literal (docstrings apart; comments are not read) that spells the repeat mark
  (`` <x``): only game_messages parses it;
* in a loop or comprehension over a board's messages (``<x>.messages``,
  ``getattr(<x>, "messages", ...)``, a name ``messages``), the raw line read exactly:
  ``line in ...`` / ``line == ...`` / ``line.endswith(...)`` / ``line.fullmatch(...)`` /
  ``<pattern>.fullmatch(line)``.  Substring reads (``"…" in line``, ``line.startswith``) are not
  touched by the mark and are not reported.

    python scripts/message_line_lint.py      # exit 1 on a finding
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
HOME = "game_messages.py"
MARK = " <x"
EXACT_METHODS = frozenset({"endswith", "fullmatch"})


def _docstrings(tree) -> set:
    nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                nodes.add(id(body[0].value))
    return nodes


def _is_messages(node) -> bool:
    """``node`` is a board's message lines."""
    if isinstance(node, ast.Attribute):
        return node.attr == "messages"
    if isinstance(node, ast.Name):
        return node.id == "messages"
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr":
        return (len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)
                and node.args[1].value == "messages")
    if isinstance(node, ast.BoolOp):
        return _is_messages(node.values[0])
    return False


def _raw(node, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def _exact_reads(nodes, name: str) -> list[int]:
    """Lines where ``name`` (a raw message line) is read exactly."""
    found = []
    for root in nodes:
        for node in ast.walk(root):
            if isinstance(node, ast.Compare):
                operands = [node.left, *node.comparators]
                for index, op in enumerate(node.ops):
                    left, right = operands[index], operands[index + 1]
                    if (isinstance(op, (ast.In, ast.NotIn)) and _raw(left, name)) or (
                            isinstance(op, (ast.Eq, ast.NotEq)) and (_raw(left, name) or _raw(right, name))):
                        found.append(node.lineno)
                        break
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in EXACT_METHODS and _raw(node.func.value, name):
                    found.append(node.lineno)
                elif node.func.attr == "fullmatch" and any(_raw(arg, name) for arg in node.args):
                    found.append(node.lineno)
    return found


def _loops(tree):
    """(target name, nodes that read it) of every loop over a board's messages."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)):
            for generator in node.generators:
                if _is_messages(generator.iter) and isinstance(generator.target, ast.Name):
                    parts = [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]
                    yield generator.target.id, [*parts, *generator.ifs]
        elif isinstance(node, ast.For):
            if _is_messages(node.iter) and isinstance(node.target, ast.Name):
                yield node.target.id, node.body


def findings(root: Path = POLICY_ROOT) -> list[str]:
    out = []
    for path in sorted(root.glob("*.py")):
        if path.name == HOME:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        docstrings = _docstrings(tree)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings and MARK in node.value):
                out.append(f"{path.name}:{node.lineno}: the repeat mark spelled outside game_messages "
                           f"(ask game_messages.line_text / repeats)")
        for name, nodes in _loops(tree):
            for line in sorted(set(_exact_reads(nodes, name))):
                out.append(f"{path.name}:{line}: a board's message line read exactly without its repeat "
                           f"mark stripped (ask game_messages.shows / line_text)")
    return out


def main() -> int:
    found = findings()
    for line in found:
        print(line)
    print(f"message_line_lint: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
