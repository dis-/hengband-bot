"""Which test modules a landing runs (owner decision 2026-12-13).

Owner (2026-12-13), asked 「肥大化している検査に意味はあるのか？時間とリソースを浪費しているだけになっていないか？」,
chose 「縮める」: 「取り込みで走らせるのは、その直しの試験と、同じ関数を見る試験だけにします。14日より古い記録の
試験は走らせるのをやめ、既知の失敗の一覧も使うのをやめます。」  This replaces the 2026-12-10 import-graph
selection (changed modules, their direct importers and one level through non-hub carriers).

The rule, read from git (the branch tip's tree, never the working tree):

* **own** (never cut): every ``tests/test*.py`` the branch added or modified (``git diff base...rev``)
  that still exists at the tip.
* **sibling**: every other ``tests/test*.py`` at the tip that

  - names, as a whole word, a function or method whose body the branch changed: the ``def`` names
    enclosing a changed line of a ``src/hengbot``, ``scripts`` or ``ops`` ``*.py`` file, read from the
    AST of the merge-base (removed lines) and of the tip (added lines).  A name changed in
    ``scripts``/``ops`` counts only in a test that imports or names that tool module, never in the
    bot's recorded tests (coordinator 2026-12-13); dunder names and the
    ``GENERIC_NAMES`` below are skipped (they match half the suite and say nothing), and so is a
    one-plain-word name found in more than ``PLAIN_WORD_HITS`` recent modules; and
  - was added to git at most ``RECENT_DAYS`` (14) days before the tip's commit date (the most recent
    ``--diff-filter=A`` author date of the path, one ``git log`` for every test file).

  Older modules are never selected as siblings.  Above ``ceiling`` (default 8) the newest siblings
  are kept (ties by module name) and the rest are returned as ``left_out`` and printed, never cut
  silently.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent.parent
# Most sibling modules a landing runs; a branch's own tests are never cut.  Coordinator 2026-12-13:
# 9 recorded sibling modules took 12 minutes on two lanes (the landing of shrink-tests-lints-1213).
DEFAULT_CEILING = 8
# Owner 2026-12-13 「14日より古い記録の試験は走らせるのをやめ」.
RECENT_DAYS = 14
# Directories whose changed ``*.py`` give the changed function names.
SOURCE_DIRS = ('src/hengbot', 'scripts', 'ops')
# A changed name that is one plain lowercase word (``observe``) and is found in more recent test
# modules than this is a common word there, not the change: it selects nothing (``plain_words``).
PLAIN_WORD_HITS = 12
# Function names that a word search would find in most test modules without naming the change.
GENERIC_NAMES = frozenset({
    'main', 'run', 'key', 'keys', 'get', 'set', 'add', 'check', 'select', 'emit', 'apply',
    'update', 'parse', 'write', 'read', 'load', 'save', 'start', 'stop', 'reset', 'step', 'test',
    'setUp', 'tearDown', 'setUpClass', 'tearDownClass', 'wrapper', 'inner', 'helper',
})


# ---------------------------------------------------------------- git
def git(*args: str, cwd: Path = ROOT, check: bool = True) -> str:
    run = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace')
    if check and run.returncode:
        raise RuntimeError(f'git {" ".join(args)}: {run.stderr.strip()}')
    return run.stdout


def blobs(specs: list[str], cwd: Path = ROOT) -> dict[str, str | None]:
    """``rev:path`` -> text (None when missing), through one ``git cat-file --batch``."""
    if not specs:
        return {}
    batch = subprocess.run(['git', 'cat-file', '--batch'], cwd=cwd, capture_output=True,
                           input=''.join(f'{spec}\n' for spec in specs).encode())
    data = batch.stdout
    out: dict[str, str | None] = {}
    offset = 0
    for spec in specs:
        end = data.index(b'\n', offset)
        header = data[offset:end].split()
        if header[-1] == b'missing':
            out[spec] = None
            offset = end + 1
            continue
        size = int(header[2])
        start = end + 1
        out[spec] = data[start:start + size].decode('utf-8', errors='replace')
        offset = start + size + 1
    return out


def test_paths(rev: str, cwd: Path = ROOT) -> list[str]:
    """Every ``tests/test*.py`` at ``rev``."""
    listing = git('ls-tree', '--name-only', rev, '--', 'tests/', cwd=cwd)
    return sorted(path for path in listing.splitlines() if is_test_path(path))


def is_test_path(path: str) -> bool:
    parts = path.split('/')
    return len(parts) == 2 and parts[0] == 'tests' and parts[1].startswith('test') and parts[1].endswith('.py')


def module_name(path: str) -> str:
    return path[:-3].replace('/', '.')


def added_dates(rev: str, cwd: Path = ROOT) -> dict[str, date]:
    """path -> the most recent author date at which a ``tests/*.py`` path was added (one git call)."""
    text = git('log', rev, '--no-renames', '--diff-filter=A', '--name-only', '--format=format:@@@%as',
               '--', 'tests/', cwd=cwd)
    return parse_added_dates(text)


def parse_added_dates(text: str) -> dict[str, date]:
    out: dict[str, date] = {}
    current: date | None = None
    for line in text.splitlines():
        if line.startswith('@@@'):
            current = date.fromisoformat(line[3:].strip())
        elif line.strip() and current is not None:
            path = line.strip()
            if path not in out or current > out[path]:
                out[path] = current
    return out


# ---------------------------------------------------------------- changed function names
_HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')


@dataclass
class FileChange:
    old_path: str | None                   # None for an added file
    new_path: str | None                   # None for a deleted file
    old_lines: set[int] = field(default_factory=set)
    new_lines: set[int] = field(default_factory=set)


def changed_lines(diff: str) -> list[FileChange]:
    """The changed lines of each file of a ``git diff -U0 --no-renames`` text, by side.

    A pure deletion inside a file has no new-side line; the two new-side lines around the cut are
    taken instead, so the function the lines left from is found in the tip too.
    """
    out: list[FileChange] = []
    current: FileChange | None = None
    in_header = False
    for line in diff.splitlines():
        if line.startswith('diff --git '):
            current = FileChange(None, None)
            out.append(current)
            in_header = True
            continue
        if current is None:
            continue
        if in_header and line.startswith('--- '):
            source = line[4:].strip()
            current.old_path = source[2:] if source.startswith('a/') else None
            continue
        if in_header and line.startswith('+++ '):
            target = line[4:].strip()
            current.new_path = target[2:] if target.startswith('b/') else None
            continue
        match = _HUNK.match(line)
        if not match:
            continue
        in_header = False
        old_start, old_count = int(match.group(1)), int(match.group(2) or 1)
        new_start, new_count = int(match.group(3)), int(match.group(4) or 1)
        current.old_lines.update(range(old_start, old_start + old_count))
        if new_count:
            current.new_lines.update(range(new_start, new_start + new_count))
        elif current.new_path is not None:
            current.new_lines.update((new_start, new_start + 1))
    return out


def enclosing_defs(source: str | None, lines: set[int]) -> set[str]:
    """Names of every function or method whose span (decorators included) holds one of ``lines``."""
    if not source or not lines:
        return set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = min([node.lineno, *(item.lineno for item in node.decorator_list)])
            last = node.end_lineno or node.lineno
            if any(first <= line <= last for line in lines):
                found.add(node.name)
    return found


def meaningful(name: str) -> bool:
    return not (name.startswith('__') and name.endswith('__')) and name not in GENERIC_NAMES


def changed_defs(base: str, rev: str, cwd: Path = ROOT) -> list[str]:
    """The function names the branch changed (``base`` is the merge-base)."""
    return sorted({name for names in changed_defs_by_file(base, rev, cwd).values() for name in names})


def changed_defs_by_file(base: str, rev: str, cwd: Path = ROOT) -> dict[str, list[str]]:
    """path -> the function names the branch changed in it (``base`` is the merge-base)."""
    diff = git('diff', '-U0', '--no-color', '--no-renames', base, rev, '--',
               *(f'{folder}/*.py' for folder in SOURCE_DIRS), cwd=cwd)
    changes = changed_lines(diff)
    specs = ([f'{base}:{change.old_path}' for change in changes if change.old_path]
             + [f'{rev}:{change.new_path}' for change in changes if change.new_path])
    texts = blobs(specs, cwd)
    out: dict[str, list[str]] = {}
    for change in changes:
        names: set[str] = set()
        if change.old_path:
            names |= enclosing_defs(texts.get(f'{base}:{change.old_path}'), change.old_lines)
        if change.new_path:
            names |= enclosing_defs(texts.get(f'{rev}:{change.new_path}'), change.new_lines)
        kept = sorted(name for name in names if meaningful(name))
        if kept:
            path = change.new_path or change.old_path
            out[path] = sorted(set(out.get(path, [])) | set(kept))
    return out


def is_tool_path(path: str) -> bool:
    """A file of ``scripts`` or ``ops``: its changed names select only the tests of that tool."""
    return path.split('/', 1)[0] in ('scripts', 'ops')


def tool_reference(path: str) -> re.Pattern:
    """How a test module imports or names the tool ``path``.

    ``scripts/x.py`` is on the test runner's path, so its stem is the reference; an ``ops`` module is
    referenced as ``ops.x`` or ``from ops import ... x`` (its stems ``check``/``land`` are common words).
    """
    stem = re.escape(Path(path).stem)
    if path.startswith('ops/'):
        return re.compile(rf'ops\.{stem}(?![A-Za-z0-9_])|from ops import [^\n]*(?<![A-Za-z0-9_]){stem}(?![A-Za-z0-9_])')
    return re.compile(rf'(?<![A-Za-z0-9_]){stem}(?![A-Za-z0-9_])')


def names_pattern(names: list[str]) -> re.Pattern | None:
    if not names:
        return None
    alternatives = '|'.join(re.escape(name) for name in sorted(names, key=lambda item: (-len(item), item)))
    return re.compile(rf'(?<![A-Za-z0-9_])(?:{alternatives})(?![A-Za-z0-9_])')


# ---------------------------------------------------------------- the selection
@dataclass
class Selection:
    own: list[str]
    sibling: list[str]                     # newest first, all candidates before the ceiling
    changed_defs: list[str]
    ceiling: int
    reference: str                         # the tip's commit date the 14 days count from
    hits: dict[str, list[str]] = field(default_factory=dict)   # sibling -> names it mentions
    selected: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    plain_words: list[str] = field(default_factory=list)       # changed names not searched (PLAIN_WORD_HITS)

    @property
    def kept_siblings(self) -> list[str]:
        return self.selected[len(self.own):]

    def as_dict(self) -> dict:
        return {'own': self.own, 'sibling': self.sibling, 'changed_defs': self.changed_defs,
                'ceiling': self.ceiling, 'reference': self.reference, 'recent_days': RECENT_DAYS,
                'hits': self.hits, 'selected': self.selected, 'left_out': self.left_out,
                'plain_words': self.plain_words}


def choose(own: list[str], candidates: dict[str, date], ceiling: int = DEFAULT_CEILING,
           reference: date | None = None, recent_days: int = RECENT_DAYS,
           hits: dict[str, list[str]] | None = None, defs: list[str] | None = None) -> Selection:
    """The selection from the branch's own test modules and the sibling candidates.

    ``candidates`` maps a test module that names a changed function to the date it was added;
    those added more than ``recent_days`` before ``reference`` are dropped, the rest ranked newest
    first (ties by name) and cut at ``ceiling``.  ``own`` is never cut.
    """
    own = sorted(set(own))
    reference = reference or date.today()
    recent = {name: added for name, added in candidates.items()
              if name not in own and (reference - added).days <= recent_days}
    ranked = sorted(recent, key=lambda name: (-recent[name].toordinal(), name))
    selection = Selection(own, ranked, sorted(defs or []), ceiling, reference.isoformat(),
                          {name: (hits or {}).get(name, []) for name in ranked})
    keep = max(0, ceiling)
    selection.selected = [*own, *ranked[:keep]]
    selection.left_out = ranked[keep:]
    return selection


def select_for(rev: str, base: str = 'main', ceiling: int = DEFAULT_CEILING, cwd: Path = ROOT) -> Selection:
    merge_base = git('merge-base', base, rev, cwd=cwd).strip()
    changed = [line for line in git('diff', '--name-only', '--no-renames', merge_base, rev, cwd=cwd).splitlines()
               if line]
    tests = test_paths(rev, cwd)
    at_tip = set(tests)
    own = [module_name(path) for path in changed if path in at_tip]
    by_file = changed_defs_by_file(merge_base, rev, cwd)
    defs = sorted({name for names in by_file.values() for name in names})
    reference = date.fromisoformat(git('show', '-s', '--format=%cs', rev, cwd=cwd).strip())
    bot_pattern = names_pattern(sorted({name for path, names in by_file.items() if not is_tool_path(path)
                                        for name in names}))
    tools = [(tool_reference(path), names_pattern(names)) for path, names in by_file.items() if is_tool_path(path)]
    found_in: dict[str, list[str]] = {}
    ages: dict[str, date] = {}
    if by_file:
        ages = added_dates(rev, cwd)
        recent = [path for path in tests if path in ages
                  and (reference - ages[path]).days <= RECENT_DAYS and module_name(path) not in own]
        texts = blobs([f'{rev}:{path}' for path in recent], cwd)
        for path in recent:
            found = names_found(texts.get(f'{rev}:{path}') or '', bot_pattern, tools)
            if found:
                found_in[path] = found
    plain = plain_words(defs, found_in)
    candidates: dict[str, date] = {}
    hits: dict[str, list[str]] = {}
    for path, found in found_in.items():
        kept = [name for name in found if name not in plain]
        if kept:
            candidates[module_name(path)] = ages[path]
            hits[module_name(path)] = kept
    selection = choose(own, candidates, ceiling, reference, RECENT_DAYS, hits, defs)
    selection.plain_words = sorted(plain)
    return selection


def names_found(text: str, bot_pattern: re.Pattern | None,
                tools: list[tuple[re.Pattern, re.Pattern | None]]) -> list[str]:
    """The changed names a test module's text mentions.

    A name changed in ``src/hengbot`` counts wherever it appears.  A name changed in a tool
    (``scripts``/``ops``) counts only in a test that imports or names that tool: coordinator
    2026-12-13, the landing of this rule's own branch matched ``ops``/``scripts`` names in eight
    recorded bot tests that a tooling diff cannot break.
    """
    found = set(bot_pattern.findall(text)) if bot_pattern is not None else set()
    for reference, pattern in tools:
        if pattern is not None and reference.search(text):
            found |= set(pattern.findall(text))
    return sorted(found)


def plain_words(defs: list[str], found_in: dict[str, list[str]]) -> set[str]:
    """Changed names that are one plain word and found in more than ``PLAIN_WORD_HITS`` recent modules.

    Measured 2026-12-13 on 5373a0343b: the navigator's ``observe`` was found in 28 recent modules
    (``shop:observe-and-leave`` reasons, other classes' ``observe``), none about the change.
    """
    counts = {name: sum(1 for found in found_in.values() if name in found) for name in defs}
    return {name for name, count in counts.items()
            if re.fullmatch(r'[a-z]+', name) and count > PLAIN_WORD_HITS}
