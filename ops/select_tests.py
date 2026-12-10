"""Which test modules a landing runs (owner decision 2026-12-10).

Owner (2026-12-10): 「範囲を広げて一覧外をゼロに — 変えたファイルと、それを読み込む試験のモジュールを走らせ、
一覧に無い失敗が1件でもあれば取り込みを止めます。全体の試験は走らせません。」

The rule, read from the branch tip's tree (not the working tree), by a static AST import scan:

* A *changed module* is a changed or added ``src/hengbot/*.py`` (``hengbot.x``), ``tests/*.py``,
  ``scripts/*.py`` or ``ops/*.py`` (helpers such as ``support`` or ``known_failures_check`` are
  importable as bare names because the test runner puts ``tests`` and ``scripts`` on ``PYTHONPATH``).
* The selected set is:
  - **changed**: every changed or added ``tests/test*.py`` that still exists at the tip;
  - **direct**: every ``tests/test*.py`` that imports a changed module;
  - **one-level**: every ``tests/test*.py`` that imports a *carrier*: a module (src, test helper or
    another test module) that itself directly imports a changed module and is not a *hub*.  A hub is a
    module imported directly by more than ``HUB_FANIN`` test modules (``hengbot.model`` 1229,
    ``hengbot.policy`` 802, ``hengbot.cli`` 486, ``tests.policy_fixtures`` 137, ... on 2026-12-10):
    one level through ``hengbot.policy`` alone reaches 861 modules for a one-file change of
    ``haste_sustain`` (measured on 29d57f0242), which is most of the suite.  Only one level: the
    transitive closure of ``hengbot`` reaches almost every test from almost any module (hours).
    A changed hub still selects every test that imports it directly (the direct group).
* Above ``ceiling`` modules the set is cut, never silently: changed tests first, then direct importers,
  then one-level importers; inside the direct and one-level groups the modules that import the
  *most* changed modules come first, ties by module name.  Everything left out is returned (and printed).

The ceiling (``DEFAULT_CEILING``) was set from measurements on 2026-12-10 (MAINTAINABILITY.md section 9).
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
# Measured 2026-12-10 (MAINTAINABILITY.md section 9).  The selection, before the ceiling:
#   29d57f0242 (haste_sustain):          1 changed + 7 direct + 34 one-level = 42 modules
#   ca66b44cf4 (7 home/town modules):    1 changed + 123 direct + 377 one-level = 501 modules
#   9b7201ca10 / 05ee660075 (policy...): 3 changed + 809 direct + 326 one-level = 1138 modules
# The 42 modules of 29d57f0242 ran in 3689 s with --workers 1 --batch 6 (88 s a module: the
# recorded-replay modules restore large checkpoints); --workers 2 ran a 7-module sample in 184 s
# against 324 s with one lane and the same failures.  24 modules on two lanes is about 20 minutes.
DEFAULT_CEILING = 24
# A module imported directly by more test modules than this carries no one-level selection.
HUB_FANIN = 100
# Top-level directories whose ``*.py`` are modules of the graph (``tests.x``, ``scripts.x``, ``ops.x``).
TOP_PACKAGES = ('tests', 'scripts', 'ops')
# Directories the test runner puts on PYTHONPATH, so ``import x`` may name ``tests/x.py`` or ``scripts/x.py``.
BARE_PATH_PACKAGES = ('tests', 'scripts')


# ---------------------------------------------------------------- reading a tree
def git(*args: str, cwd: Path = ROOT, check: bool = True) -> str:
    run = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace')
    if check and run.returncode:
        raise RuntimeError(f'git {" ".join(args)}: {run.stderr.strip()}')
    return run.stdout


def tree_sources(rev: str, cwd: Path = ROOT) -> dict[str, str]:
    """path -> text of every ``src/hengbot/*.py`` and ``tests/*.py`` at ``rev`` (one cat-file process)."""
    listing = git('ls-tree', '-r', rev, '--', 'src/hengbot', *TOP_PACKAGES, cwd=cwd)
    wanted: list[tuple[str, str]] = []
    for line in listing.splitlines():
        meta, path = line.split('\t', 1)
        _, kind, sha = meta.split()
        if kind != 'blob' or not path.endswith('.py'):
            continue
        parts = path.split('/')
        if (parts[0] == 'src' and len(parts) == 3) or (parts[0] in TOP_PACKAGES and len(parts) == 2):
            wanted.append((path, sha))
    if not wanted:
        return {}
    batch = subprocess.run(['git', 'cat-file', '--batch'], cwd=cwd, capture_output=True,
                           input=''.join(f'{sha}\n' for _, sha in wanted).encode())
    data = batch.stdout
    out: dict[str, str] = {}
    offset = 0
    for path, _ in wanted:
        end = data.index(b'\n', offset)
        size = int(data[offset:end].split()[2])
        start = end + 1
        out[path] = data[start:start + size].decode('utf-8', errors='replace')
        offset = start + size + 1
    return out


def changed_paths(base: str, rev: str, cwd: Path = ROOT) -> list[str]:
    """``git diff --name-only base...rev`` (the branch's own changes since it left ``base``)."""
    return [line for line in git('diff', '--name-only', f'{base}...{rev}', cwd=cwd).splitlines() if line]


# ---------------------------------------------------------------- the import graph
def module_name(path: str) -> str | None:
    parts = path.split('/')
    if parts[0] == 'src' and len(parts) == 3 and parts[1] == 'hengbot' and parts[2].endswith('.py'):
        stem = parts[2][:-3]
        return 'hengbot' if stem == '__init__' else f'hengbot.{stem}'
    if parts[0] in TOP_PACKAGES and len(parts) == 2 and parts[1].endswith('.py'):
        return f'{parts[0]}.{parts[1][:-3]}'
    return None


def is_test_module(name: str) -> bool:
    return name.startswith('tests.test')


def imports_of(source: str, name: str, known: set[str]) -> set[str]:
    """The known modules ``source`` (module ``name``) imports anywhere in its body."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    package = name.rsplit('.', 1)[0]
    found: set[str] = set()

    def add(candidate: str) -> None:
        if candidate in known:
            found.add(candidate)
            return
        for package in BARE_PATH_PACKAGES:  # a bare name through PYTHONPATH=tests;scripts
            if f'{package}.{candidate}' in known:
                found.add(f'{package}.{candidate}')
                return

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package if node.level == 1 else package.rsplit('.', node.level - 1)[0]
                module = f'{base}.{node.module}' if node.module else base
            else:
                module = node.module or ''
            add(module)
            for alias in node.names:
                add(f'{module}.{alias.name}')
    found.discard(name)
    return found


@dataclass
class Graph:
    imports: dict[str, set[str]]           # module -> modules it imports directly

    @classmethod
    def from_sources(cls, sources: dict[str, str]) -> 'Graph':
        names = {path: module_name(path) for path in sources}
        known = {name for name in names.values() if name}
        return cls({name: imports_of(sources[path], name, known)
                    for path, name in names.items() if name})

    def test_modules(self) -> list[str]:
        return sorted(name for name in self.imports if is_test_module(name))


# ---------------------------------------------------------------- the selection
@dataclass
class Selection:
    changed_tests: list[str]
    direct: list[str]                      # ranked
    one_level: list[str]                   # ranked
    changed_modules: list[str]
    ceiling: int
    selected: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)

    @property
    def universe(self) -> list[str]:
        return [*self.changed_tests, *self.direct, *self.one_level]

    def as_dict(self) -> dict:
        return {'changed_modules': self.changed_modules, 'changed_tests': self.changed_tests,
                'direct': self.direct, 'one_level': self.one_level, 'ceiling': self.ceiling,
                'selected': self.selected, 'left_out': self.left_out}


def select(graph: Graph, changed: list[str], ceiling: int = DEFAULT_CEILING,
           hub_fanin: int = HUB_FANIN) -> Selection:
    changed_modules = sorted({name for name in map(module_name, changed) if name and name in graph.imports})
    changed_set = set(changed_modules)
    changed_tests = sorted(name for name in changed_modules if is_test_module(name))
    # Modules that directly import a changed module (the "one level" carriers).
    fanin: dict[str, int] = {}
    for name in graph.test_modules():
        for dep in graph.imports[name]:
            fanin[dep] = fanin.get(dep, 0) + 1
    carriers = {name for name, deps in graph.imports.items()
                if deps & changed_set and fanin.get(name, 0) <= hub_fanin} - changed_set
    direct_hits: dict[str, int] = {}
    level_hits: dict[str, int] = {}
    for name in graph.test_modules():
        if name in changed_set:
            continue
        deps = graph.imports[name]
        hits = len(deps & changed_set)
        if hits:
            direct_hits[name] = hits
            continue
        via = len(deps & carriers)
        if via:
            level_hits[name] = via

    def ranked(hits: dict[str, int]) -> list[str]:
        return sorted(hits, key=lambda item: (-hits[item], item))

    selection = Selection(changed_tests, ranked(direct_hits), ranked(level_hits), changed_modules, ceiling)
    universe = selection.universe
    keep = max(ceiling, len(changed_tests))  # the branch's own tests always run
    selection.selected = universe[:keep]
    selection.left_out = universe[keep:]
    return selection


def select_for(rev: str, base: str = 'main', ceiling: int = DEFAULT_CEILING, cwd: Path = ROOT) -> Selection:
    return select(Graph.from_sources(tree_sources(rev, cwd)), changed_paths(base, rev, cwd), ceiling)
