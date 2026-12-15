#!/usr/bin/env python3
"""The game's kill lines are spelled in hengbot.game_messages only.

n1-a life-550 (2026-12-16): melee_effect kept its own list of kill lines without
「…を葬り去った。」, read eight one-blow kills of イウォーク as eight blows that did no damage, and
melee counted nothing for the rest of the life.  policy_constants.FIXED_TARGET_DEFEAT_VERBS lacked
the same line.  Every reader asks ``game_messages.killed`` (or names the game_messages constants
it reads).  This lint reads ``src/hengbot`` and fails on a string literal (docstrings and comments
apart) outside game_messages.py that holds a kill phrase of ``PHRASES``.

    python scripts/kill_line_lint.py      # exit 1 on a finding
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
HOME = "game_messages.py"
# The stems of the kill lines of game_messages (monster-damage.cpp show_kill_message,
# monrace-definition.cpp get_died_message), Japanese and English.
PHRASES = (
    "を葬り去った", "を倒した", "を殺した", "は死んだ", "は爆発して",
    "You have slain", "You have killed", "You have destroyed", "you have slain", "you have killed",
    "you have destroyed", " dies.", " is destroyed.", " explodes and dies", " explodes into tiny shreds",
)


def _docstrings(tree) -> set:
    nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                nodes.add(id(body[0].value))
    return nodes


def findings(root: Path = POLICY_ROOT) -> list[str]:
    out = []
    for path in sorted(root.glob("*.py")):
        if path.name == HOME:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        docstrings = _docstrings(tree)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings):
                for phrase in PHRASES:
                    if phrase in node.value:
                        out.append(f"{path.name}:{node.lineno}: kill phrase {phrase!r} outside "
                                   f"game_messages (ask game_messages.killed)")
                        break
    return out


def main() -> int:
    found = findings()
    for line in found:
        print(line)
    print(f"kill_line_lint: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
