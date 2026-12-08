#!/usr/bin/env python3
"""Every place the policy stops the bot on purpose is listed and classified.

MAINTAINABILITY.md rule 2 (2026-11-27): a requirement the character cannot meet (attack, HP, a
quest it will not take, a sold-out item) never stops the bot; it gives up that stage and goes on.
A stop (``blocked``, ``livelock``, an empty key) is allowed only when a mechanism broke (no route,
a screen that does not advance, a key out of step).

A *stop reason* is a decision reason the driver halts on (``cli._policy_final_stop_required``):

* a member of ``policy_constants.POLICY_FINAL_STOP_REASONS`` or a reason starting with one of
  ``POLICY_FINAL_STOP_PREFIXES`` or the ``ownership:`` prefixes cli tests beside them
  (``OWNERSHIP_STOP_PREFIXES``, checked against cli.py's text);
* ``livelock:exhausted`` (cli stops at once: ``livelock-exhausted``);
* any ``town:blocked:*`` (since 2026-11-30 it carries no key unless it steps off an entrance, and
  cli stops at once: town_blocked_carry; before, cli stopped after ``TOWN_BLOCKED_STOP_LIMIT`` of
  them in one visit), and the
  other ``<family>:blocked:*`` / ``stop:*`` reasons (``quest:blocked:*`` holds end in the loop
  guard or in a final stop).

A *stop site* is an assignment of a reason fragment to a slot a composer sends under a stop
prefix (``SLOTS``: ``x._town_blocked_reason = <fragment>``, resolved through locals and the
callers' arguments), or a string (a literal, an f-string's resolved shape, a module constant or an
imported one: reason_registry_lint.Scanner resolves them) with a stop reason's shape inside a
function of ``src/hengbot``, where it is sent rather than read: not inside a comparison, a
``startswith`` / ``is_stop`` / ``.get`` test, a subscript or a dict key.  Its key is
``<module>:<function>: <shape>`` (a shape keeps ``*`` for the parts that cannot be resolved).

``scripts/designed_stop_lint_sites.json`` lists every site with a reviewed ``kind``:

* ``mechanism``: a route, screen or input failure (allowed by rule 2);
* ``requirement``: stops because a requirement is unmet (not allowed by rule 2).  Each such entry
  must carry ``"debt": "<why it cannot release yet>"``: the list of them is the to-do list;
* ``owner-halt``: a deliberate halt the owner asked for by name.

The lint fails when a site is not in the list (a new stop must be classified), when an entry has
no valid kind, or when a ``requirement`` entry has no ``debt``.  Listed entries no longer found are
reported (shrink the list by hand).  ``--sites`` prints every site with its kind; ``--add-new``
appends the unlisted sites as ``"kind": "unclassified"`` for review (still failing until
classified).

Ratchet (2026-11-30, the town stops recur in the same classes): the number of sites classified
``requirement``, and separately the number of sites whose reason starts with ``town:blocked``
(any kind), may not rise over ``designed_stop_lint_baseline.json``.  ``--write-baseline`` rewrites
it and refuses to raise either count unless ``--allow-increase "<reason>"`` is given.

Carry seam (2026-11-30, the third stop of one shape in two days: a town:blocked:* reason on a step or
a wait the next decision repeated until loop-detected): ``HengbotPolicy.choose_key`` must hand its
key to ``town_blocked_carry.carry`` as its last write of the key, so a town:blocked:* reason
carries only the halt (no key: cli stops at once) or the step off an entrance.

Route-none class check (2026-12-01, n1-a life-546 11:22:56, town:blocked:home-full-surplus-store-
unreachable: the full-Home relief's walk had no step after the Home was settled for the visit, the
same class as the earlier "a store this visit cannot serve stops the town" stops): the branch taken
when a store route has no step this visit is optional work that cannot be completed in this town.
It closes that work (the departure / closure path: give the stage up, carry the ware, go on) and
never names a town stop.  A finding is an assignment of ``_town_blocked_reason`` or a call of
``_town_blocked_key`` inside the branch where ``<name> is None`` (or after an ``if <name> is not
None:`` whose body returns), ``<name>`` being assigned from a call named ``*approach_step``
(``_shopping_approach_step``, the one answer to "can I walk to that store now").  A route whose work
is essential to leave town may stop only when listed in ``ROUTE_NONE_ESSENTIAL`` with why.  Not a
ratchet: any unlisted finding fails.

Equipment-terminal class check (2026-12-01, n1-a life-546 17:37:31,
equipment-transaction:home-route-repeat-terminal: the boot swap's Home route failed twice while
the full-Home relief held the Home, every slot was worn, and the repeat bound halted the bot): the
equipment transaction's repeat bounds and terminals end the transaction for the visit (its swap is
optional: the worn kit departs) and never halt.  A stop site, or a member of
``POLICY_FINAL_STOP_REASONS``, whose reason is ``equipment-transaction:*`` naming a ``terminal``
or a ``repeat`` fails unless listed in ``EQUIPMENT_TERMINAL_HALTS`` with why an essential
invariant is broken.  Not a ratchet.

Equipment refusal class check (2026-12-05, n1-a life-546 11:13:47, town:blocked:stage-deadline:
equipment: the swap's Home route refused while the visit's full-Home record stood, the blocked
session abandoned and planned again, 16 waits): a blocker ``_abandon_blocked_equipment_transaction``
keeps no failure memory for (the next plan is unchanged) and some ``_block_equipment_transaction``
sends must be listed in ``EQUIPMENT_REFUSAL_RESOLUTIONS`` with resolving functions that close the
swap for the visit (assign ``_equipment_transaction_visit_closure``) and a property test naming the
blocker and the resolvers.  Not a ratchet.

Quest give-up class check (2026-12-01, n1-b life-424 19:57:24, quest:blocked:sweep-nothing-comes: three
Dagons asleep in a room the plan's walk may not enter, the room sweep's seventh stop of one meaning): a
quest block meaning "nothing left to do here" (no monster comes, nothing found, no route, the rounds
spent) ends in leaving the quest (quest_give_up), never in a halt.  A stop site or final reason matching
``QUEST_NOTHING_LEFT`` (or named in ``QUEST_NOTHING_LEFT_NAMED``) fails unless listed in
``QUEST_GIVE_UP_DEBT`` with what it protects; the list only shrinks.  Not a ratchet.

An empty key (``None`` from ``choose_key``, cli's ``no-key-exhausted``) is not inventoried: every
producer returns ``None`` for "not mine", so the halting empty key has no source site.
"""
from __future__ import annotations

import ast
from collections import Counter
import json
from pathlib import Path
import re
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import reason_registry_lint as registry  # noqa: E402  -- puts src on the path
from reason_registry_lint import WILD, Scanner, repository_sources  # noqa: E402

from hengbot import policy_constants  # noqa: E402

POLICY_ROOT = registry.POLICY_ROOT
LIST_PATH = SCRIPTS / 'designed_stop_lint_sites.json'
BASELINE_PATH = SCRIPTS / 'designed_stop_lint_baseline.json'
LABEL = 'designed-stop-lint'
KINDS = ('mechanism', 'requirement', 'owner-halt')

# cli._policy_final_stop_required tests these beside POLICY_FINAL_STOP_PREFIXES.
OWNERSHIP_STOP_PREFIXES = ('ownership:holder-silent:', 'ownership:declaration-',
                           'ownership:contract-conflict:fundraising:')
FINAL_REASONS = frozenset(policy_constants.POLICY_FINAL_STOP_REASONS) | {'livelock:exhausted'}
FINAL_PREFIXES = tuple(policy_constants.POLICY_FINAL_STOP_PREFIXES) + OWNERSHIP_STOP_PREFIXES
BLOCKED_FAMILY = re.compile(r'^[a-z][a-z0-9-]*:blocked:|^stop:')

# Calls whose string arguments are read (tested, looked up), not sent.
_READ_CALLS = frozenset({
    'startswith', 'endswith', 'removeprefix', 'removesuffix', 'partition', 'rpartition', 'split',
    'find', 'index', 'count', 'get', 'pop', 'discard', 'remove', 'is_stop', 'stop_message',
    'stationary', 'lookup', 'is_survival', 'replace', 'setdefault', 'print', 'format', 'len',
    'registration',
})
# Attributes a reason fragment is parked in before a composer sends it under a prefix
# (``policy._town_blocked_reason = "pack-full-no-room"``; ``_town_blocked_key`` sends
# ``town:blocked:<it>``).  The assignment is the site.
SLOTS = {'_town_blocked_reason': 'town:blocked:'}


def halts(shape: str) -> str | None:
    """How the driver halts on ``shape``: ``final``, ``town-fuse``, ``blocked`` or None."""
    if shape in FINAL_REASONS or shape.startswith(FINAL_PREFIXES):
        return 'final'
    if shape.startswith('town:blocked:'):
        return 'town-fuse'
    if BLOCKED_FAMILY.match(shape):
        return 'blocked'
    return None


_PARTS = (ast.JoinedStr, ast.FormattedValue, ast.BinOp, ast.IfExp, ast.BoolOp, ast.Tuple,
          ast.List, ast.Set, ast.Starred)


def _is_part(node, parent) -> bool:
    """``node`` is a piece of a bigger string expression (resolved as the whole)."""
    return isinstance(parent, (ast.JoinedStr, ast.FormattedValue)) or (
        isinstance(parent, ast.BinOp) and isinstance(parent.op, ast.Add))


def _read_context(node, parents) -> bool:
    """``node`` is compared, tested or looked up rather than sent."""
    child = node
    parent = parents.get(id(node))
    while parent is not None:
        if isinstance(parent, ast.Compare):
            return True
        if isinstance(parent, ast.Subscript):
            return child is parent.slice
        if isinstance(parent, ast.Dict):
            return any(child is key for key in parent.keys)
        if isinstance(parent, ast.Call):
            callee = parent.func.attr if isinstance(parent.func, ast.Attribute) else (
                parent.func.id if isinstance(parent.func, ast.Name) else None)
            return callee in _READ_CALLS and child is not parent.func
        if isinstance(parent, ast.keyword):
            child, parent = parent, parents.get(id(parent))
            continue
        if not isinstance(parent, _PARTS):
            return False
        child, parent = parent, parents.get(id(parent))
    return False


def _resolvable(scanner: Scanner, module: str, node) -> bool:
    """Only literals and module (or imported) constants: a parameter or a local is the caller's
    site, found where its value is written."""
    if isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)):
        return True
    if isinstance(node, ast.Name):
        known = scanner.modules[module]
        return node.id in known.constants or node.id in known.imports
    return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)


def _walk(tree):
    """Every node once, with its parent and the qualified name of the function around it (None at
    module level), and the parent map ``_read_context`` climbs."""
    parents: dict[int, ast.AST] = {}
    out = []
    stack = [(tree, '', None)]
    while stack:
        node, prefix, function = stack.pop()
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
            out.append((child, function))
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f'{prefix}{child.name}'
                stack.append((child, name + '.', name))
            elif isinstance(child, ast.ClassDef):
                stack.append((child, f'{prefix}{child.name}.', function))
            else:
                stack.append((child, prefix, function))
    return out, parents


_CANDIDATES = (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Name, ast.Attribute)


def stop_sites(sources: dict[str, str]) -> dict[str, tuple[str, int, str]]:
    """``<module>:<function>: <shape>`` -> (module, first line, how it halts)."""
    scanner = Scanner(sources)
    sites: dict[str, tuple[str, int, str]] = {}
    constants: dict[tuple[str, str], set] = {}
    for module in sorted(sources):
        nodes, parents = _walk(scanner.modules[module].tree)
        for node, function in nodes:
            if function is None:
                continue
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    prefix = SLOTS.get(target.attr) if isinstance(target, ast.Attribute) else None
                    if prefix is None:
                        continue
                    try:
                        values = scanner.resolve(module, node.value, node.value)
                    except RecursionError:
                        values = {WILD}
                    for value in values:
                        _add(sites, module, function, node.lineno, registry._normal(prefix + value))
                continue
            if not isinstance(node, _CANDIDATES):
                continue
            if isinstance(node, ast.Constant):
                if not isinstance(node.value, str) or halts(node.value) is None:
                    continue
            elif isinstance(node, ast.BinOp) and not isinstance(node.op, ast.Add):
                continue
            if _is_part(node, parents.get(id(node))) or not _resolvable(scanner, module, node):
                continue
            if isinstance(node, ast.JoinedStr) and any(
                    isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Attribute)
                    and part.value.attr in SLOTS for part in node.values):
                continue  # the composer of a parked fragment: the slot's assignments are the sites
            try:
                if isinstance(node, ast.Name):
                    cache = (module, node.id)
                    if cache not in constants:
                        constants[cache] = scanner._resolve_constant(module, node.id)
                    shapes = constants[cache]
                elif isinstance(node, ast.Constant):
                    shapes = {node.value}
                else:
                    shapes = scanner.resolve(module, node, node)
            except RecursionError:
                continue
            shapes = [shape for shape in shapes
                      if shape != WILD and not shape.startswith(WILD) and halts(shape)]
            if not shapes or _read_context(node, parents):
                continue
            for shape in shapes:
                _add(sites, module, function, node.lineno, shape)
    return dict(sorted(sites.items()))


def _add(sites: dict, module: str, function: str, line: int, shape: str) -> None:
    if shape == WILD or shape.startswith(WILD):
        return
    how = halts(shape)
    if how is None:
        return
    key = f'{module}:{function}: {shape}'
    if key not in sites or line < sites[key][1]:
        sites[key] = (module, line, how)


def load_list(path: Path = LIST_PATH) -> dict[str, dict]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf-8'))['sites']


def write_list(entries: dict[str, dict], path: Path = LIST_PATH) -> None:
    payload = {
        '_comment': ('Reviewed stop sites (MAINTAINABILITY.md rule 2, 2026-11-27). Keys are '
                     '<module>:<function>: <reason shape>. kind: mechanism | requirement | '
                     'owner-halt; a requirement entry carries "debt" (why it cannot release yet). '
                     'python scripts/designed_stop_lint.py --sites lists the sites.'),
        'sites': dict(sorted(entries.items())),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n',
                    encoding='utf-8', newline='\n')


def check(sites: dict[str, tuple], entries: dict[str, dict]) -> tuple[list[str], list[str]]:
    """(failures, stale entries)."""
    failures = []
    for key in sites:
        entry = entries.get(key)
        if entry is None:
            failures.append(f'unlisted stop site (classify it in {LIST_PATH.name}): {key}')
            continue
        kind = entry.get('kind')
        if kind not in KINDS:
            failures.append(f'kind must be one of {"/".join(KINDS)} (got {kind!r}): {key}')
        elif kind == 'requirement' and not str(entry.get('debt', '')).strip():
            failures.append(f'requirement stop without "debt" (rule 2 forbids it; say why it '
                            f'cannot release yet): {key}')
    stale = sorted(key for key in entries if key not in sites)
    return failures, stale


def cli_prefixes_drift(cli_source: str) -> list[str]:
    return [f'OWNERSHIP_STOP_PREFIXES entry {prefix!r} no longer appears in cli.py; re-read '
            '_policy_final_stop_required' for prefix in OWNERSHIP_STOP_PREFIXES
            if repr(prefix).strip("'") not in cli_source]


# The one seam where a town:blocked:* reason gets its key (town_blocked_carry, 2026-11-30): the
# public decision's exit hands every key to ``town_blocked_carry.carry``, which lets a
# town:blocked:* reason carry only the halt (or the step off an entrance), and no later line of
# ``choose_key`` writes the key again.
CARRY_SEAM = ('policy', 'HengbotPolicy', 'choose_key', 'town_blocked_carry', 'carry')


def carry_seam_failures(sources: dict[str, str]) -> list[str]:
    """``choose_key`` passes its key through ``town_blocked_carry.carry`` last."""
    module, owner, function, carrier, name = CARRY_SEAM
    tree = ast.parse(sources.get(module, ''))
    method = next((node for cls in tree.body if isinstance(cls, ast.ClassDef) and cls.name == owner
                   for node in cls.body
                   if isinstance(node, ast.FunctionDef) and node.name == function), None)
    if method is None:
        return [f'{module}.{owner}.{function} not found: re-read the town:blocked carry seam']
    seam = None
    writes = []
    for node in ast.walk(method):
        if not isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not any(isinstance(target, ast.Name) and target.id == 'key' for target in targets):
            continue
        value = node.value
        if (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                and value.func.attr == name and isinstance(value.func.value, ast.Name)
                and value.func.value.id == carrier):
            seam = node.lineno
        writes.append(node.lineno)
    if seam is None:
        return [f'{owner}.{function} does not hand its key to {carrier}.{name} (a town:blocked:* '
                'reason may carry only the halt, MAINTAINABILITY.md 2)']
    later = [line for line in writes if line > seam]
    return [f'{owner}.{function} writes the key again after {carrier}.{name} (line {line}): the '
            'town:blocked carry seam must be the last write' for line in later]


# Route-none class check (module docstring).  The calls that answer "is there a step to that store
# this visit"; a name assigned from one is the route answer.
ROUTE_STEP_CALL = re.compile(r'approach_step$')
# '<module>:<function>' -> why the work behind that route is essential to leaving town (its None
# may stop the town).  Every other route's None closes its work.
# Empty since 2026-12-01: the food restock's None (policy_shop ``_released_restock_store_key``)
# goes on with one trip's food carried and otherwise hands the shortage to the town end's
# survival leaf (n1-a life-546 20:44:06, town:blocked:restock-store-unreachable with 10.5 of 11
# rations).
ROUTE_NONE_ESSENTIAL: dict[str, str] = {}


# Equipment-terminal class check (module docstring).  The reasons of the equipment transaction's
# repeat bounds and terminals.
EQUIPMENT_TERMINAL = re.compile(r'^equipment-transaction:[a-z0-9-]*(?:terminal|repeat)[a-z0-9-]*$')
# reason -> why the transaction's state breaks an essential invariant (the only allowed halt).
EQUIPMENT_TERMINAL_HALTS: dict[str, str] = {
    'equipment-transaction:restore-blocked-terminal': (
        'a piece the session took off is owed back and neither the pack nor the known Home holds '
        'it: the worn slot it left would depart empty'),
}


def equipment_terminal_failures(sites: dict[str, tuple], final_reasons=None,
                                halting: dict[str, str] | None = None,
                                ) -> tuple[list[str], list[str]]:
    """(failures, stale ``halting`` keys): equipment-transaction terminals that halt unlisted."""
    halting = EQUIPMENT_TERMINAL_HALTS if halting is None else halting
    final_reasons = FINAL_REASONS if final_reasons is None else final_reasons
    failures = []
    used = set()
    named = {key.split(': ', 1)[1]: key for key in sites}
    named.update({reason: f'POLICY_FINAL_STOP_REASONS: {reason}' for reason in final_reasons
                  if reason not in named})
    for reason, where in sorted(named.items()):
        if not EQUIPMENT_TERMINAL.match(reason):
            continue
        if reason in halting:
            used.add(reason)
            continue
        failures.append(
            f'{where}: an equipment-transaction terminal or repeat bound halts the bot: close the '
            'transaction for the visit (the worn kit departs) and go on, or list it in '
            'EQUIPMENT_TERMINAL_HALTS with the essential invariant it protects (MAINTAINABILITY.md 2)')
    return failures, sorted(reason for reason in halting if reason not in used)


# ==== Equipment refusal class check (n1a-546-equip-home-route-1205, 2026-12-05) =====================
# n1-a life-546 2026-12-05 11:13:47, town:blocked:stage-deadline:equipment: the town key refused the
# swap's Home route (``home-route-unavailable``, a wait) because the visit's full-Home record stood,
# the next decision abandoned the blocked session (``abandon-blocked``, a wait) and the optimizer
# planned the same swap again, 16 times.  An abandonment on most blockers records the failed pieces
# (``_equipment_transaction_failed_items``), so the next plan leaves them out and the cycle cannot
# return.  The blockers ``_abandon_blocked_equipment_transaction`` exempts from that memory (a refused
# route is no failure of the pieces) leave the next plan unchanged: such a blocker, once some
# ``_block_equipment_transaction`` sends it, must be ended by a resolving action that closes the
# swap for the visit (assigns ``_equipment_transaction_visit_closure``), and a property test must
# drive every cause of it to that end.  blocker -> (resolving functions, property test).
EQUIPMENT_ABANDON_SEAM = '_abandon_blocked_equipment_transaction'
EQUIPMENT_BLOCK_CALL = '_block_equipment_transaction'
EQUIPMENT_REFUSAL_RESOLUTIONS: dict[str, tuple[tuple[str, ...], str]] = {
    'home-route-unavailable': (
        # The record's refusal closes at once; another route refusal closes on its repeat.
        ('_close_equipment_home_full_route', '_close_equipment_route_repeat'),
        'tests/test_equipment_route_refusal_property.py'),
}


def _exempt_blockers(sources: dict[str, str]) -> set[str]:
    """The blockers the abandonment tests with ``'<blocker>' in ...blockers...`` (no failure memory)."""
    exempt = set()
    for source in sources.values():
        for node in ast.walk(ast.parse(source)):
            if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == EQUIPMENT_ABANDON_SEAM):
                continue
            for test in ast.walk(node):
                if (isinstance(test, ast.Compare) and len(test.ops) == 1
                        and isinstance(test.ops[0], ast.In)
                        and isinstance(test.left, ast.Constant) and isinstance(test.left.value, str)
                        and 'blockers' in ast.unparse(test.comparators[0])):
                    exempt.add(test.left.value)
    return exempt


def equipment_refusal_failures(sources: dict[str, str], resolutions=None, root=None) -> list[str]:
    """Every failure-memory-exempt blocker a block sends has a registered closing resolver and
    a property test naming the blocker and its resolvers (module comment above)."""
    resolutions = EQUIPMENT_REFUSAL_RESOLUTIONS if resolutions is None else resolutions
    root = REPOSITORY if root is None else root
    sent, closers = set(), set()
    for source in sources.values():
        for node in ast.walk(ast.parse(source)):
            if (isinstance(node, ast.Call) and _called_name(node) == EQUIPMENT_BLOCK_CALL
                    and node.args and isinstance(node.args[0], ast.Constant)):
                sent.add(node.args[0].value)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                    isinstance(inner, ast.Assign) and any(
                        isinstance(target, ast.Attribute)
                        and target.attr == '_equipment_transaction_visit_closure'
                        for target in inner.targets)
                    for inner in ast.walk(node)):
                closers.add(node.name)
    exempt = _exempt_blockers(sources)
    failures = []
    for blocker in sorted(exempt & sent):
        entry = resolutions.get(blocker)
        if entry is None:
            failures.append(
                f'{EQUIPMENT_ABANDON_SEAM} keeps no failure memory for {blocker!r}, which a block '
                'sends: the abandoned swap is planned again unchanged.  List it in '
                'EQUIPMENT_REFUSAL_RESOLUTIONS with the action that closes the swap for the visit '
                'and the property test that drives it (MAINTAINABILITY.md 2)')
            continue
        resolvers, test = entry
        for name in resolvers:
            if name not in closers:
                failures.append(f'EQUIPMENT_REFUSAL_RESOLUTIONS[{blocker!r}]: {name} does not '
                                'exist or does not close the swap for the visit '
                                '(_equipment_transaction_visit_closure)')
        path = root / test
        if not path.is_file():
            failures.append(f'EQUIPMENT_REFUSAL_RESOLUTIONS[{blocker!r}]: {test} does not exist')
            continue
        text = path.read_text(encoding='utf-8')
        missing = [name for name in (blocker, *resolvers) if name not in text]
        if missing:
            failures.append(f'EQUIPMENT_REFUSAL_RESOLUTIONS[{blocker!r}]: {test} does not name '
                            + ', '.join(missing))
    failures += [f'EQUIPMENT_REFUSAL_RESOLUTIONS entry no longer names an exempt blocker a block '
                 f'sends (remove it): {blocker}' for blocker in sorted(set(resolutions) - (exempt & sent))]
    return failures


# ==== Quest give-up class check (q33-sweep-1201, 2026-12-01; a block of its own) ====================
# n1-b life-424 (Quest 33, 2026-12-01 19:57:24): quest:blocked:sweep-nothing-comes halted the bot with
# three Dagons asleep in a room the plan's walk may not enter, the seventh stop of the room-sweep family
# in two weeks (nothing-comes 11-19, 11-20, 11-23, 11-25, 11-26; nothing-left 11-25).  A quest block whose
# meaning is "nothing left to do here" (no monster comes, nothing found, no route, the rounds spent) is no
# broken mechanism: the plan has run out of rungs, and the end of that is leaving the quest (the quest
# fails, owner 2026-11-17 「固定クエストの失敗処理（諦めて帰還）はそんなに手厚くしなくていい」; quest_give_up),
# never a halt (MAINTAINABILITY.md 2).  A stop site, or a member of POLICY_FINAL_STOP_REASONS, whose
# reason is such a quest block fails unless listed in ``QUEST_GIVE_UP_DEBT`` with what it protects and
# why it does not leave yet.  The list only shrinks: an entry no longer sent fails until removed.  Not a
# ratchet file: new members fail outright.
QUEST_NOTHING_LEFT = re.compile(
    r'^quest:blocked:[a-z0-9*-]*(?:nothing|rounds|exhausted|no-line|route|unreachable|not-visible|'
    r'not-found|split)[a-z0-9*-]*$')
# Named by meaning where the name carries no token: the navigator's "the plan has no step and no patrol
# applies" (quest_navigator.decide).
QUEST_NOTHING_LEFT_NAMED = frozenset({'quest:blocked:execute'})
# reason -> what the stop protects / why it does not leave the quest yet (the debt).  2026-12-01.
QUEST_GIVE_UP_DEBT: dict[str, str] = {
    'quest:blocked:quest-patrol-rounds': (
        'kill_all_patrol on a KILL_ALL floor no room sweep runs: five detect-and-patrol rounds found '
        "nothing (the room sweep's floors already give up on it, quest_sweep_end); debt: leave by "
        'quest_give_up there too'),
    'quest:blocked:quest25-patrol-rounds': (
        "Q25's phase battle walked its patrol rounds with the quest open; debt: leave by quest_give_up"),
    'quest:blocked:quest25-sealed-pocket-no-line': (
        'Q25: remembered monsters only in sealed cells no melted wall opens a line to; debt: leave by '
        'quest_give_up (owner 2026-11-15 「手段が無ければ帰還」 is done there for the no-melt case only)'),
    'quest:blocked:placement-sweep-route': (
        'the placement sweep has no route to the next placement; debt: leave by quest_give_up'),
    'quest:blocked:q2-breach-route': (
        "Q2's breach corridor has no route; debt: leave by quest_give_up"),
    'quest:blocked:q2-blue-confirm-route': (
        "Q2's blue-recovery confirmation has no route; debt: leave by quest_give_up"),
    'quest:blocked:q2-ammo-exhausted': (
        "Q2's shots ran out with no ammunition to recover; debt: leave by quest_give_up"),
    'quest:blocked:q34-throw-point-unreachable': (
        "Q34's approved throwing point has no route (its NEVER_MOVE targets are thrown at from there "
        'only); debt: leave by quest_give_up'),
    'quest:blocked:opening-lantern-unreachable': (
        "Q34's opening lantern has no route (quest_opening_light gives up when it is gone or dry); "
        'debt: give up the same way'),
    'quest:blocked:opening-route': (
        'the Q34 -> mining kit -> Q1 opening route cannot continue in town (a town errand, not a quest '
        'floor); debt: give the opening up and go on'),
    'quest:blocked:fixed-target-not-visible': (
        "Q34's fixed target cannot be confirmed from its approved point; debt: leave by quest_give_up"),
    'quest:blocked:sweep-split': (
        "a room sweep with every stop on a cell where both sides' summoners act (a hold: the loop guard "
        'ends it); debt: quest_sweep_end (wake, then give up) as for nothing-comes'),
    'quest:blocked:execute': (
        "the quest navigator's plan has no step and no patrol applies (not a KILL_ALL floor); debt: "
        'leave by quest_give_up'),
}


def quest_give_up_failures(sites: dict[str, tuple], final_reasons=None,
                           debt: dict[str, str] | None = None) -> tuple[list[str], list[str]]:
    """(failures, stale ``debt`` keys): quest blocks meaning "nothing left to do here" that halt the
    bot instead of leaving the quest (the block above)."""
    debt = QUEST_GIVE_UP_DEBT if debt is None else debt
    final_reasons = FINAL_REASONS if final_reasons is None else final_reasons
    failures = []
    used = set()
    named = {key.split(': ', 1)[1]: key for key in sites}
    named.update({reason: f'POLICY_FINAL_STOP_REASONS: {reason}' for reason in final_reasons
                  if reason not in named})
    for reason, where in sorted(named.items()):
        if not (QUEST_NOTHING_LEFT.match(reason) or reason in QUEST_NOTHING_LEFT_NAMED):
            continue
        if reason in debt:
            used.add(reason)
            continue
        failures.append(
            f'{where}: a quest block meaning "nothing left to do here" halts the bot: end it in leaving '
            "the quest (quest_give_up.leave_key; the room sweep's quest_sweep_end), or list it in "
            'QUEST_GIVE_UP_DEBT with what it protects (MAINTAINABILITY.md 2)')
    return failures, sorted(reason for reason in debt if reason not in used)
# ==== end of the quest give-up class check ==========================================================


# ==== Survival-halt class check (food-ready-halt-1201, 2026-12-01; a block of its own) ==============
# n1-a life-546 (2026-12-01 22:22:43): town:blocked:survival:food_ready with a full stomach and 15
# Rations' worth (a dive eats 10): the food leaf's adequacy counted the Zul trip's extra food.  A
# town:blocked:survival:<leaf> halt is named only by the town end (town_terminal
# ``town_end_stop_reason``), and only for a leaf the one answer of "may the dive leave without it"
# (departure_leaf_classes ``departs_when_spent``: its TOP_UP adequacy lines and the MUST_HAVE
# floors) refuses.  A finding: another function parks a ``survival:`` fragment in
# ``_town_blocked_reason``; the town end's material stops asking ``departs_when_spent``; or a TOP_UP
# adequacy line reads a trip's own extra target (``TRIP_TARGETS``).  Not a ratchet.
SURVIVAL_STOP_NAMER = ('town_terminal', 'town_end_stop_reason')
# Callables that size a special trip's own target (asked by the trip's own gate, never by the
# dive's adequacy).
TRIP_TARGETS = frozenset({'extra_food_items'})


def _parks_survival(node) -> bool:
    for value in ast.walk(node):
        if isinstance(value, ast.Constant) and isinstance(value.value, str)                 and value.value.startswith('survival:'):
            return True
        if isinstance(value, ast.JoinedStr) and value.values and isinstance(
                value.values[0], ast.Constant) and str(value.values[0].value).startswith('survival:'):
            return True
    return False


def survival_halt_failures(sources: dict[str, str]) -> list[str]:
    """Survival halts named outside the town end, or past the one adequacy answer."""
    failures = []
    for module in sorted(sources):
        try:
            tree = ast.parse(sources[module])
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(
                    isinstance(target, ast.Attribute) and target.attr == '_town_blocked_reason'
                    for target in node.targets) and _parks_survival(node.value):
                failures.append(f'{module}.py:{node.lineno}: a survival halt is named outside '
                                f'{".".join(SURVIVAL_STOP_NAMER)}: let the town end ask '
                                'departure_leaf_classes.departs_when_spent (MAINTAINABILITY.md 2)')
    terminal = sources.get(SURVIVAL_STOP_NAMER[0], '')
    if 'departure_leaf_classes.departs_when_spent(' not in terminal:
        failures.append('town_terminal.py: the town end no longer asks '
                        'departure_leaf_classes.departs_when_spent before a survival halt')
    if 'f"survival:{' not in terminal:
        failures.append('town_terminal.py: town_end_stop_reason no longer names survival halts; '
                        'update SURVIVAL_STOP_NAMER')
    try:
        top_up = ast.parse(sources.get('departure_leaf_classes', ''))
    except SyntaxError:
        top_up = None
    adequacy = set()
    for node in ast.walk(top_up) if top_up is not None else ():
        if isinstance(node, ast.Call):
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', None)
            if name:
                adequacy.add(name)
    for module in ('policy', 'policy_supply', 'departure_leaf_classes'):
        try:
            tree = ast.parse(sources.get(module, ''))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name in adequacy | {'_food_adequate'}
                    and node.name.endswith('_adequate')):
                called = {getattr(call.func, 'attr', getattr(call.func, 'id', None))
                          for call in ast.walk(node) if isinstance(call, ast.Call)}
                for trip in sorted(called & TRIP_TARGETS):
                    failures.append(f'{module}.py:{node.lineno}: the adequacy line {node.name} '
                                    f'reads the trip target {trip}: the dive leaves without it '
                                    '(the trip keeps its own gate)')
    failures += must_have_producer_failures(sources)
    # The weapon leaf's rescue re-arms before the town end names its stop, taking back the hands a
    # mining set holds (n1-b life-426 2026-12-01; n1-e life-005 2026-12-08: the set closed as
    # unfinishable no longer lent them and the stop came with the weapon in the pack).
    rescues = sources.get('departure_rescues', '')
    if ('reclaim_at_town_end(' not in rescues
            or '"combat_weapon_ready": Rescue(("combat-rearm",' not in rescues):
        failures.append('departure_rescues.py: combat_weapon_ready has no combat-rearm rescue that '
                        'takes back the hands a mining set holds (mining_loadout.reclaim_at_town_end) '
                        'before the town end stops')
    return failures


# MUST_HAVE leaf (departure_leaf_classes) -> the producers that can satisfy it in town before the
# town end may name its survival halt (2026-12-01, n1-b life-426 23:29:22: combat_weapon_ready
# with the sword in the pack, the re-arm held off by a stalled mining set).
MUST_HAVE_PRODUCERS: dict[str, tuple[str, ...]] = {
    'combat_weapon_ready': ('_town_restore_weapon_key', '_home_rearm_key', 'reclaim_at_town_end'),
    'teleport_items_safe': ('_town_restore_weapon_key',),
    'inventory_weight_ready': ('_overweight_surplus_sale_key', 'relief_spent_key'),
    'depth_abilities': ('_fundraising_key',),
    'destruction_carried': ('_home_settle',),
}


# MUST_HAVE leaf -> the property test that drives its producers over the states the town's own
# rules leave behind (a swap's hand batch, the mining digger, a deposit, a take), or 'debt: <why>'.
# A listed test must exist and name the leaf and one of its producers (2026-12-05, n1-a life-546
# 03:12: the swap's off-hand batch wore the war hammer beside the digger, and
# _town_restore_weapon_key -- a listed producer -- read only the pack and answered nothing).
MUST_HAVE_RESTORE_PROPERTIES: dict[str, str] = {
    'combat_weapon_ready': 'tests/test_combat_weapon_restore_property.py',
    'inventory_weight_ready': 'tests/test_weight_answer_property.py',
    'teleport_items_safe': 'debt: no town rule wears an anti-teleport piece (equipment_rules: '
                           'NO_TELE is forbidden for exploration); Q25 wears it in the dungeon',
    'depth_abilities': 'debt: the equipment swap of a missing ability is its own recovery '
                       '(equipment_capacity survival_room); no property drives the fundraising',
    'destruction_carried': 'debt: the Home settle is the only producer; no property yet drives '
                           'the deposits of carried staves',
}
REPOSITORY = SCRIPTS.parent


def must_have_restore_failures(leaves, producers, properties=None, root=None) -> list[str]:
    """Every MUST_HAVE leaf lists the property of its restoring producers, or its debt."""
    properties = MUST_HAVE_RESTORE_PROPERTIES if properties is None else properties
    root = REPOSITORY if root is None else root
    failures = []
    for leaf in leaves:
        entry = properties.get(leaf)
        if not entry:
            failures.append(f'departure_leaf_classes.MUST_HAVE {leaf}: list in '
                            'MUST_HAVE_RESTORE_PROPERTIES the property test that drives its '
                            'producers over the states town rules leave (or its debt)')
            continue
        if entry.startswith('debt:'):
            if not entry.removeprefix('debt:').strip():
                failures.append(f'MUST_HAVE_RESTORE_PROPERTIES[{leaf!r}]: a debt says why')
            continue
        path = root / entry
        if not path.is_file():
            failures.append(f'MUST_HAVE_RESTORE_PROPERTIES[{leaf!r}]: {entry} does not exist')
            continue
        text = path.read_text(encoding='utf-8')
        if leaf not in text or not any(name in text for name in producers.get(leaf, ())):
            failures.append(f'MUST_HAVE_RESTORE_PROPERTIES[{leaf!r}]: {entry} names neither the '
                            'leaf nor one of its MUST_HAVE_PRODUCERS')
    return failures


def must_have_producer_failures(sources: dict[str, str], producers=None,
                                properties=None) -> list[str]:
    """Every MUST_HAVE leaf names the town producers that satisfy it, and each exists; and the
    property test that drives them (``must_have_restore_failures``)."""
    producers = MUST_HAVE_PRODUCERS if producers is None else producers
    try:
        classes = ast.parse(sources.get('departure_leaf_classes', ''))
    except SyntaxError:
        return []
    leaves: list[str] = []
    for node in ast.walk(classes):
        if (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
                and node.target.id == 'MUST_HAVE' and isinstance(node.value, ast.Dict)):
            leaves = [key.value for key in node.value.keys if isinstance(key, ast.Constant)]
    defined = {node.name for source in sources.values() for node in ast.walk(ast.parse(source))
               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    failures = []
    for leaf in leaves:
        if not producers.get(leaf):
            failures.append(f'departure_leaf_classes.MUST_HAVE {leaf}: list the producers that '
                            'satisfy it in MUST_HAVE_PRODUCERS before its survival halt')
            continue
        for name in producers[leaf]:
            if name not in defined:
                failures.append(f'MUST_HAVE_PRODUCERS[{leaf!r}]: producer {name} no longer exists')
    return failures + must_have_restore_failures(leaves, producers, properties)
# ==== end of the survival-halt class check ==========================================================


def _called_name(call: ast.Call) -> str | None:
    func = call.func
    return func.attr if isinstance(func, ast.Attribute) else (
        func.id if isinstance(func, ast.Name) else None)


def _stops_town(statements) -> list[int]:
    """Lines in ``statements`` that name a town stop (the parked fragment or its composer)."""
    lines = []
    for statement in statements:
        for node in ast.walk(statement):
            if isinstance(node, ast.Assign) and any(
                    isinstance(target, ast.Attribute) and target.attr in SLOTS
                    for target in node.targets):
                lines.append(node.lineno)
            elif isinstance(node, ast.Call) and _called_name(node) == '_town_blocked_key':
                lines.append(node.lineno)
    return lines


def _route_test(test, steps: set[str]) -> tuple[str, bool] | None:
    """(name, True) for ``name is None``, (name, False) for ``name is not None`` (the first route
    comparison of an ``and`` chain decides)."""
    nodes = test.values if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And) else [test]
    for node in nodes:
        if (isinstance(node, ast.Compare) and len(node.ops) == 1
                and isinstance(node.left, ast.Name) and node.left.id in steps
                and isinstance(node.comparators[0], ast.Constant)
                and node.comparators[0].value is None
                and isinstance(node.ops[0], (ast.Is, ast.IsNot))):
            return node.left.id, isinstance(node.ops[0], ast.Is)
    return None


def _assigns(statement, name: str) -> bool:
    for node in ast.walk(statement):
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.NamedExpr, ast.AugAssign, ast.AnnAssign)):
            targets = [node.target]
        else:
            continue
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            return True
    return False


def _route_none_lines(function, steps: set[str]) -> list[int]:
    """The town stops named in ``function``'s no-route branches."""
    lines: list[int] = []

    def block(statements):
        for index, statement in enumerate(statements):
            if isinstance(statement, ast.If):
                route = _route_test(statement.test, steps)
                if route is not None:
                    name, is_none = route
                    if is_none:
                        lines.extend(_stops_town(statement.body))
                    else:
                        lines.extend(_stops_town(statement.orelse))
                        if statement.body and isinstance(statement.body[-1], ast.Return):
                            # ``if step is not None: return ...``: what follows is the None branch.
                            rest = []
                            for following in statements[index + 1:]:
                                if _assigns(following, name):
                                    break
                                rest.append(following)
                            lines.extend(_stops_town(rest))
            for field in ('body', 'orelse', 'finalbody'):
                inner = getattr(statement, field, None)
                if isinstance(inner, list) and inner and isinstance(inner[0], ast.stmt):
                    block(inner)
            for handler in getattr(statement, 'handlers', ()) or ():
                block(handler.body)

    block(function.body)
    return sorted(set(lines))


def route_none_failures(sources: dict[str, str], essential: dict[str, str] | None = None,
                        ) -> tuple[list[str], list[str]]:
    """(failures, stale ``essential`` keys): town stops named where a store route has no step."""
    essential = ROUTE_NONE_ESSENTIAL if essential is None else essential
    failures = []
    used = set()
    for module in sorted(sources):
        try:
            tree = ast.parse(sources[module])
        except SyntaxError:
            continue
        stack = [(tree, '')]
        while stack:
            node, prefix = stack.pop()
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    name = prefix + child.name
                    stack.append((child, name + '.'))
                    _route_none_function(module, name, child, essential, failures, used)
                elif isinstance(child, ast.ClassDef):
                    stack.append((child, prefix + child.name + '.'))
                else:
                    stack.append((child, prefix))
    return sorted(failures), sorted(key for key in essential if key not in used)


def _route_none_function(module, name, function, essential, failures, used) -> None:
    steps = set()
    for inner in ast.walk(function):
        if (isinstance(inner, (ast.Assign, ast.NamedExpr)) and isinstance(inner.value, ast.Call)
                and ROUTE_STEP_CALL.search(_called_name(inner.value) or '')):
            targets = inner.targets if isinstance(inner, ast.Assign) else [inner.target]
            steps.update(target.id for target in targets if isinstance(target, ast.Name))
    if not steps:
        return
    key = f'{module}:{name}'
    for line in _route_none_lines(function, steps):
        if key in essential:
            used.add(key)
            continue
        failures.append(
            f'{module}.py:{line}: {key} names a town stop where a store route has no step this '
            'visit: close the work and go on (the departure / closure path), or list it in '
            'ROUTE_NONE_ESSENTIAL with why it is essential (MAINTAINABILITY.md 2)')


def ratchet_counts(sites: dict[str, tuple], entries: dict[str, dict]) -> dict[str, int]:
    """The two ratcheted counts: requirement sites, and town:blocked sites of any kind."""
    return {
        'requirement': sum(entries.get(key, {}).get('kind') == 'requirement' for key in sites),
        'town_blocked': sum(key.split(': ', 1)[1].startswith('town:blocked') for key in sites),
    }


def ratchet_failures(counts: dict[str, int], baseline: dict[str, int] | None) -> list[str]:
    if baseline is None:
        return [f'no {BASELINE_PATH.name}; record it with --write-baseline']
    return [f'{name} stop sites rose {baseline.get(name, 0)} -> {count}: a new stop on an unmet '
            'requirement breaks MAINTAINABILITY.md 2 (give up the stage and go on instead; '
            'a broken mechanism is the only stop)'
            for name, count in counts.items() if count > baseline.get(name, 0)]


def load_baseline(path: Path = BASELINE_PATH) -> dict[str, int] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding='utf-8'))['counts']


def write_baseline(counts: dict[str, int], argv, path: Path = BASELINE_PATH) -> int:
    from ratchet_baseline import allow_reason
    stored = json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    previous = (stored or {}).get('counts')
    raised = [name for name, count in counts.items()
              if previous is not None and count > previous.get(name, 0)]
    reason = allow_reason(argv)
    if raised and reason is None:
        print(f'{LABEL}: refused to raise {", ".join(raised)} (MAINTAINABILITY.md 2); give '
              '--allow-increase "<reason>" to raise')
        return 1
    increases = list((stored or {}).get('increases', []))
    if raised:
        from datetime import date
        increases.append({'date': date.today().isoformat(), 'reason': reason,
                          'raised': {name: [previous.get(name, 0), counts[name]] for name in raised}})
    payload = {
        '_comment': ('Ratchet (2026-11-30): requirement stop sites and town:blocked stop sites (any '
                     'kind) may only go down (MAINTAINABILITY.md 2). Shrink: python '
                     'scripts/designed_stop_lint.py --write-baseline; raising needs '
                     '--allow-increase "<reason>".'),
        'counts': counts,
        'increases': increases,
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8',
                    newline='\n')
    print(f'{LABEL}: wrote {counts} to {path.name}')
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    sources = repository_sources()
    sites = stop_sites(sources)
    entries = load_list()
    if '--add-new' in argv:
        added = {key: {'kind': 'unclassified', 'halts': how}
                 for key, (_module, _line, how) in sites.items() if key not in entries}
        write_list({**entries, **added})
        print(f'{LABEL}: appended {len(added)} unlisted site(s) as unclassified')
        entries = load_list()
    failures, stale = check(sites, entries)
    failures += cli_prefixes_drift(sources.get('cli', ''))
    failures += carry_seam_failures(sources)
    route_failures, route_stale = route_none_failures(sources)
    failures += route_failures
    failures += [f'ROUTE_NONE_ESSENTIAL entry no longer names a route stop (remove it): {key}'
                 for key in route_stale]
    terminal_failures, terminal_stale = equipment_terminal_failures(sites)
    failures += terminal_failures
    failures += [f'EQUIPMENT_TERMINAL_HALTS entry no longer names a halting reason (remove it): '
                 f'{reason}' for reason in terminal_stale]
    # Equipment refusal class check (n1a-546-equip-home-route-1205).
    failures += equipment_refusal_failures(sources)
    # Quest give-up class check (q33-sweep-1201).
    give_up_failures, give_up_stale = quest_give_up_failures(sites)
    failures += give_up_failures
    failures += [f'QUEST_GIVE_UP_DEBT entry no longer names a halting quest block (remove it): {reason}'
                 for reason in give_up_stale]
    # Survival-halt class check (food-ready-halt-1201).
    failures += survival_halt_failures(sources)
    counts = ratchet_counts(sites, entries)
    if '--write-baseline' in argv:
        return write_baseline(counts, argv)
    baseline = load_baseline()
    failures += ratchet_failures(counts, baseline)
    if '--sites' in argv:
        for key, (module, line, how) in sites.items():
            entry = entries.get(key, {})
            print(f'{module}.py:{line}: [{entry.get("kind", "UNLISTED")}] ({how}) {key}')
    for failure in failures:
        print(f'{LABEL}: {failure}')
    for key in stale:
        print(f'{LABEL}: listed site no longer found (remove it): {key}')
    kinds = Counter(entries.get(key, {}).get('kind', 'unlisted') for key in sites)
    print(f'{LABEL}: {len(sites)} stop site(s): '
          + ', '.join(f'{kind} {count}' for kind, count in sorted(kinds.items()))
          + f'; {len(failures)} failure(s), {len(stale)} stale entr(ies)')
    print(f'{LABEL}: ratchet ' + ', '.join(
        f'{name} {count} (baseline {(baseline or {}).get(name, "-")})' for name, count in counts.items()))
    if '--requirements' in argv:
        for key in sites:
            entry = entries.get(key, {})
            if entry.get('kind') == 'requirement':
                print(f'requirement: {key} -- debt: {entry.get("debt", "")}')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
