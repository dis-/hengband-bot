"""Every producer of an ``m`` / ``U`` key consults the NO_MAGIC seam; one question for destinations.

n1-e life-004 (2026-12-08, the Anti-magic cave 43F): the new floor's detection posted ``UCg``
81 times, each absorbed by the dungeon with no game turn.  One predicate answers "does the game
refuse the magic commands here" (``magic_absorption.refused_here``) and the class gates read it
(magic_eater_devices ``power_command_refused``, me_power_success ``fail_percent``,
anti_magic_watch ``spells_blocked``).  This lint keeps a new producer from going around them:

- A *composer* is a function that builds a magic command key: a ``+`` whose leftmost operand is
  one of ``MAGIC_LITERALS`` (``"m"``, ``"mA"``, ...) or the name ``RACIAL_KEY``.  A composer
  consults the seam itself (below), or is listed in ``magic_absorption.COMPOSERS`` (a key builder
  that decides nothing); every listed one must still compose.  ``NON_MAGIC_SITES`` are the
  compositions that are no command.
- A *producer* is a function, not itself a composer, that calls a listed composer (the call
  resolved through the module's imports).  It must *consult the seam*: call ``refused_here`` or a
  function that does, transitively (the fix point over the resolved calls of src/hengbot), else it
  fails, unless ``magic_absorption.PRODUCERS_GATED_ELSEWHERE`` names where its gate is.
- ``exploration_destination_allowed`` (the static exclusion) is called only by dungeon_knowledge
  and ``_destination_allowed`` (policy_helpers): every destination pick asks the class-aware
  question.

Limits (said, not hidden): a key composed by an attribute (``power.key``, the me_powers ``Power``
row's property) is not followed to its users; ``self.`` / ``policy.`` method calls are not
resolved.  The recorded test (tests/test_n1e_004_antimagic_me_1208_recorded.py) drives the whole
ladder on the Anti-magic cave's boards.

    python scripts/magic_command_lint.py      # exit 1 on a finding
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = ROOT / "src" / "hengbot"
sys.path.insert(0, str(ROOT / "src"))

PACKAGE = "hengbot"
SEAM = ("magic_absorption", "refused_here")
MAGIC_LITERALS = frozenset({"m", "mA", "mB", "mC", "mBp"})
MAGIC_NAMES = frozenset({"RACIAL_KEY"})
# Compositions whose ``"m" + ...`` is no command: the inn's town-travel menu letter after a walk.
NON_MAGIC_SITES = {
    ("policy_town", "TownMixin._town_inn_route_receipt"): "the inn travel menu's town letter",
    ("policy_town", "TownMixin._town_teleport_route"): "the inn travel menu's town letter",
}
STATIC_EXCLUSION = "exploration_destination_allowed"
STATIC_EXCLUSION_READERS = frozenset({("dungeon_knowledge", "exploration_destination_allowed"),
                                      ("policy_helpers", "PolicyHelpersMixin._destination_allowed")})


def _leftmost(node):
    while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        node = node.left
    return node


def _is_magic_composition(node) -> bool:
    if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)):
        return False
    left = _leftmost(node)
    if isinstance(left, ast.Constant) and left.value in MAGIC_LITERALS:
        return True
    name = left.id if isinstance(left, ast.Name) else left.attr if isinstance(left, ast.Attribute) else None
    return name in MAGIC_NAMES


class Module:
    """One module's functions (qualified names), imports and parent links."""

    def __init__(self, name: str, source: str):
        self.name = name
        self.tree = ast.parse(source)
        self.parents = {child: node for node in ast.walk(self.tree)
                        for child in ast.iter_child_nodes(node)}
        self.functions: dict[str, ast.AST] = {}
        self.top: dict[str, str] = {}  # simple name of a module-level def -> qualname
        self.modules: dict[str, str] = {}  # local alias -> hengbot module
        self.names: dict[str, tuple[str, str]] = {}  # local name -> (module, name)
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qualname = self.qualname(node)
                self.functions[qualname] = node
                if "." not in qualname:
                    self.top[node.name] = qualname
            elif isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    local = alias.asname or alias.name
                    if node.module == PACKAGE:
                        self.modules[local] = alias.name
                    elif node.module.startswith(PACKAGE + "."):
                        self.names[local] = (node.module.split(".", 1)[1], alias.name)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith(PACKAGE + "."):
                        self.modules[alias.asname or alias.name.split(".")[-1]] = \
                            alias.name.split(".", 1)[1]

    def qualname(self, node) -> str:
        parts = [node.name]
        ancestor = self.parents.get(node)
        while ancestor is not None:
            if isinstance(ancestor, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                parts.append(ancestor.name)
            ancestor = self.parents.get(ancestor)
        return ".".join(reversed(parts))

    def enclosing(self, node) -> str | None:
        """The qualname of the outermost function holding ``node`` (a nested def or lambda is
        part of the function it is written in)."""
        found = None
        ancestor = self.parents.get(node)
        while ancestor is not None:
            if isinstance(ancestor, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found = ancestor
            ancestor = self.parents.get(ancestor)
        return None if found is None else self.qualname(found)

    def resolve(self, call: ast.Call) -> tuple[str, str] | None:
        func = call.func
        if isinstance(func, ast.Name):
            if func.id in self.top:
                return self.name, self.top[func.id]
            return self.names.get(func.id)
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            module = self.modules.get(func.value.id)
            if module is not None:
                return module, func.attr
        return None


def load(root: Path = POLICY_ROOT) -> dict[str, Module]:
    return {path.stem: Module(path.stem, path.read_text(encoding="utf-8"))
            for path in sorted(root.glob("*.py"))}


def composers_found(modules) -> dict[tuple[str, str], int]:
    """(module, qualname) -> line of each function that composes a magic command key."""
    found = {}
    for module in modules.values():
        for node in ast.walk(module.tree):
            if _is_magic_composition(node) and not _is_magic_composition(module.parents.get(node)):
                function = module.enclosing(node)
                key = (module.name, function or "<module>")
                found.setdefault(key, node.lineno)
    return found


def _calls(module, function_node):
    for node in ast.walk(function_node):
        if isinstance(node, ast.Call):
            target = module.resolve(node)
            if target is not None:
                yield node, target


def seam_readers(modules) -> set[tuple[str, str]]:
    """The functions that call ``refused_here`` or a function that does (fix point)."""
    readers = {SEAM}
    calls = {}
    for module in modules.values():
        for qualname, node in module.functions.items():
            if module.enclosing(node) not in (None, qualname):
                continue  # a nested def is part of its outer function
            calls[(module.name, qualname)] = {target for _call, target in _calls(module, node)}
    changed = True
    while changed:
        changed = False
        for function, targets in calls.items():
            if function not in readers and targets & readers:
                readers.add(function)
                changed = True
    return readers


def findings(modules, composers, gated_elsewhere) -> list[str]:
    out = []
    found = {key: line for key, line in composers_found(modules).items()
             if key not in NON_MAGIC_SITES}
    listed = set(composers)
    readers = seam_readers(modules)
    for key, line in sorted(found.items()):
        if key not in listed and key not in readers:
            out.append(f"{key[0]}.py:{line}: {key[1]} composes a magic command key, consults no "
                       "NO_MAGIC gate and is not listed in magic_absorption.COMPOSERS")
    simple = {(module, qualname.split(".")[-1]) for module, qualname in listed}
    wrapping = set()  # listed builders that build by calling a listed builder
    for module_name, qualname in listed:
        module = modules.get(module_name)
        node = None if module is None else module.functions.get(qualname)
        if node is not None and any(target in simple for _call, target in _calls(module, node)):
            wrapping.add((module_name, qualname))
    for key in sorted(listed - set(found) - wrapping):
        out.append(f"{key[0]}.py: {key[1]} is listed in magic_absorption.COMPOSERS but composes "
                   "no magic command key")
    for module in modules.values():
        for node in ast.walk(module.tree):
            if not isinstance(node, ast.Call):
                continue
            target = module.resolve(node)
            if target is None or target not in simple:
                continue
            producer = module.enclosing(node)
            key = (module.name, producer or "<module>")
            if key in listed or key in readers:
                continue
            if key in gated_elsewhere:
                continue
            out.append(f"{module.name}.py:{node.lineno}: {key[1]} posts {target[0]}.{target[1]} "
                       "and consults no NO_MAGIC gate (magic_absorption.refused_here)")
    for key in sorted(gated_elsewhere):
        if key not in {(m.name, m.enclosing(n) or "<module>") for m in modules.values()
                       for n in ast.walk(m.tree) if isinstance(n, ast.Call)}:
            out.append(f"{key[0]}.py: {key[1]} is listed in PRODUCERS_GATED_ELSEWHERE but has no "
                       "call")
    for module in modules.values():
        for node in ast.walk(module.tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
            if name != STATIC_EXCLUSION:
                continue
            where = (module.name, module.enclosing(node) or "<module>")
            if where not in STATIC_EXCLUSION_READERS:
                out.append(f"{module.name}.py:{node.lineno}: {where[1]} asks the static "
                           f"{STATIC_EXCLUSION}; ask policy_helpers._destination_allowed "
                           "(the class-aware destination question)")
    return out


def main() -> int:
    from hengbot import magic_absorption
    composers = {tuple(entry.split(":", 1)) for entry in magic_absorption.COMPOSERS}
    gated = {tuple(entry.split(":", 1)) for entry in magic_absorption.PRODUCERS_GATED_ELSEWHERE}
    found = findings(load(), composers, gated)
    for line in found:
        print(line)
    print(f"magic-command-lint: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
