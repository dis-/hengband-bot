#!/usr/bin/env python3
"""Ratchet: the per-visit store-attempt ledger is touched directly in fewer places, never more.

MAINTAINABILITY.md rule 3 (2026-11-30 review of the recurring town stops): "has this store been
tried this visit, and is that still true?" is answered by the latch ``_town_store_attempted``,
which belongs to the visit (``town_visit.TownVisit.store_attempted``, forwarded under its legacy
name by ``town_visit.LEGACY_NAMES``).  Its readers test it with their own ``in`` / ``not in``,
and its writers ``pop`` and ``clear`` it by hand, beside the one setter
(``_set_town_store_attempted``); a store settled on one route stays open on another.

A finding is any access of the attribute ``_town_store_attempted`` or ``store_attempted`` (read,
write, ``del``) or the string ``"_town_store_attempted"`` (``getattr``), anywhere under
``src/hengbot`` except its owner ``town_visit.py``.

The class check (2026-12-01, the town review's class C6, n1-a life-546): a shop page left without
an operation must settle the shop in the visit's ledger through one writer, and every route that
picks a shop must read it (``hengbot.store_settlement``).  Not a ratchet: any violation fails.

* Every reason that leaves a store page (a ``last_reason`` constant followed in its block by
  ``return LEAVE_STORE_KEY``, ``_offer_store_sale_leave`` or ``_offer_execution(LEAVE_STORE_KEY,
  ...)``, and every ``rejected_reason`` constant) is in ``store_settlement.SETTLING_LEAVES`` (the
  ``choose_key`` exit settles it) or ``NON_SETTLING_LEAVES`` (with why).  A new leave reason in
  neither fails.
* The writer and the readers are wired: ``choose_key`` calls ``store_settlement.note_decision``;
  ``_shopping_approach_step`` (every walk to a shop) calls ``_store_observed_unavailable``, which
  calls ``store_settlement.settled``; the sale planners that name a ware's buyers
  (``SALE_STORE_CHOOSERS``) call ``store_settlement.open_sale_stores``; the page's sale verdict
  (``_commit_store_sale``) calls ``store_settlement.settle_item``.
* Only ``store_settlement.py`` touches the settlements (``settled_purposes``, ``settled_items``).

usage: PYTHONPATH=src python scripts/store_attempt_ledger_lint.py [--write-baseline [--allow-increase "<reason>"]]
"""
from __future__ import annotations

import ast
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from ratchet_baseline import WRITE_FLAG, Finding, function_names, gate  # noqa: E402

ROOT = SCRIPTS.parent
POLICY_ROOT = ROOT / 'src' / 'hengbot'
BASELINE = SCRIPTS / 'store_attempt_ledger_lint_baseline.json'
LABEL = 'store-attempt-ledger-lint'
ANSWER = 'the store-attempt ledger of town_visit (one reader, one writer)'
OWNER = 'town_visit.py'
ATTRIBUTES = frozenset({'_town_store_attempted', 'store_attempted'})


def findings_in(source: str, filename: str) -> list[Finding]:
    if Path(filename).name == OWNER:
        return []
    tree = ast.parse(source)
    functions = function_names(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in ATTRIBUTES:
            how = {ast.Load: 'reads', ast.Store: 'writes', ast.Del: 'deletes'}[type(node.ctx)]
            found.append(Finding(filename, node.lineno, functions.get(id(node), '<module>'),
                                 f'{how} .{node.attr}'))
        elif isinstance(node, ast.Constant) and node.value in ATTRIBUTES:
            found.append(Finding(filename, node.lineno, functions.get(id(node), '<module>'),
                                 f'names {node.value!r}'))
    return sorted(found, key=lambda finding: finding.line)


def tree_findings(root: Path = POLICY_ROOT) -> list[Finding]:
    return [finding for path in sorted(root.rglob('*.py'))
            for finding in findings_in(path.read_text(encoding='utf8'),
                                       path.relative_to(root).as_posix())]


# The class check (module docstring): the settlement's owner, its stored fields, the calls that
# leave a store page, and the functions that must call the writer or a reader.
SETTLEMENT_OWNER = 'store_settlement.py'
# The ledger's own definition (policy_types.TownVisitLedger) declares the fields.
SETTLEMENT_DEFINITION = 'policy_types.py'
SETTLEMENT_FIELDS = frozenset({'settled_purposes', 'settled_items'})
LEAVE_CALLS = frozenset({'_offer_store_sale_leave'})
# (file, function) -> the call it must make.
WIRING = {
    ('policy.py', 'choose_key'): 'note_decision',
    ('policy_shop.py', '_shopping_approach_step'): '_store_observed_unavailable',
    ('policy_shop.py', '_store_observed_unavailable'): 'settled',
    ('town_terminal.py', '_commit_store_sale'): 'settle_item',
}
SALE_STORE_CHOOSERS = {
    ('policy_home.py', '_overweight_surplus_sale_key'): 'open_sale_stores',
    ('overweight_departure.py', 'shed_candidates'): 'open_sale_stores',
}


def _call_name(node) -> str | None:
    function = node.func
    return function.attr if isinstance(function, ast.Attribute) else getattr(function, 'id', None)


def _leaves_store(statement) -> bool:
    if (isinstance(statement, ast.Return) and isinstance(statement.value, ast.Name)
            and statement.value.id == 'LEAVE_STORE_KEY'):
        return True
    for node in ast.walk(statement):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node)
        if name in LEAVE_CALLS:
            return True
        if (name == '_offer_execution' and node.args and isinstance(node.args[0], ast.Name)
                and node.args[0].id == 'LEAVE_STORE_KEY'):
            return True
    return False


def leave_reasons(source: str, filename: str) -> list[Finding]:
    """The reason constants that leave a store page (``Finding.expression``: the constant)."""
    tree = ast.parse(source)
    functions = function_names(tree)
    found = []
    for node in ast.walk(tree):
        for field in ('body', 'orelse', 'finalbody'):
            body = getattr(node, field, None)
            if not isinstance(body, list):
                continue
            for at, statement in enumerate(body):
                if not (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                        and isinstance(statement.targets[0], ast.Attribute)
                        and statement.targets[0].attr == 'last_reason'):
                    continue
                if not any(_leaves_store(later) for later in body[at + 1:]):
                    continue
                for constant in ast.walk(statement.value):
                    if isinstance(constant, ast.Constant) and isinstance(constant.value, str):
                        found.append(Finding(filename, statement.lineno,
                                             functions.get(id(statement), '<module>'),
                                             constant.value))
        if (isinstance(node, ast.keyword) and node.arg == 'rejected_reason'
                and isinstance(node.value, ast.Constant)):
            found.append(Finding(filename, node.value.lineno,
                                 functions.get(id(node.value), '<module>'), node.value.value))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for argument, default in zip(node.args.kwonlyargs, node.args.kw_defaults):
                if argument.arg == 'rejected_reason' and isinstance(default, ast.Constant):
                    found.append(Finding(filename, default.lineno, node.name, default.value))
    return found


def _calls_in(source: str, function: str) -> set:
    definition = next((node for node in ast.walk(ast.parse(source))
                       if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                       and node.name == function), None)
    if definition is None:
        return set()
    return {_call_name(node) for node in ast.walk(definition) if isinstance(node, ast.Call)}


def class_findings(sources: dict[str, str], classified) -> list[str]:
    """The class check's violations over ``sources`` ({path under src/hengbot: text}); empty when
    the tree passes.  ``classified``: store_settlement.classified."""
    problems = []
    for filename, source in sources.items():
        for finding in leave_reasons(source, filename):
            if not classified(finding.expression):
                problems.append(f'{finding.render()}: leave reason {finding.expression!r} is in '
                                'neither store_settlement.SETTLING_LEAVES nor NON_SETTLING_LEAVES')
        if Path(filename).name in {SETTLEMENT_OWNER, SETTLEMENT_DEFINITION}:
            continue
        for node in ast.walk(ast.parse(source)):
            if ((isinstance(node, ast.Attribute) and node.attr in SETTLEMENT_FIELDS)
                    or (isinstance(node, ast.Constant) and node.value in SETTLEMENT_FIELDS)):
                problems.append(f'{filename}:{node.lineno}: touches the settlements outside '
                                f'{SETTLEMENT_OWNER}')
    for (filename, function), call in {**WIRING, **SALE_STORE_CHOOSERS}.items():
        if call not in _calls_in(sources.get(filename, ''), function):
            problems.append(f'{filename}: {function} does not call {call} (store_settlement)')
    return problems


def tree_sources(root: Path = POLICY_ROOT) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): path.read_text(encoding='utf8')
            for path in sorted(root.rglob('*.py'))}


def main(argv=None, *, root: Path = POLICY_ROOT, baseline: Path = BASELINE) -> int:
    argv = sys.argv[1:] if argv is None else argv
    code = gate(label=LABEL, lint='store_attempt_ledger_lint', answer=ANSWER,
                findings=tree_findings(root), baseline_path=baseline, argv=argv)
    if WRITE_FLAG in argv or root != POLICY_ROOT:
        # The class check reads the real tree (its wiring is the tree's); a ratchet run over
        # another root (the injected-violation tests) is the ratchet's alone.
        return code
    sys.path.insert(0, str(root.parent))
    from hengbot.store_settlement import classified
    problems = class_findings(tree_sources(root), classified)
    for problem in problems:
        print(f'{LABEL}: {problem}')
    print(f'{LABEL}: class check (store_settlement): {len(problems)} violation(s)')
    return 1 if problems else code


if __name__ == '__main__':
    raise SystemExit(main())
