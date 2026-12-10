#!/usr/bin/env python3
"""Every dungeon wait has a row in the one wait table (reasons.WAIT_ROWS).

Owner 2026-12-10 「待ちの理由を1つの表にまとめ、そこで切り替えます」: the haste upkeep's dose takes the
place of a pure wait whatever its reason (haste_sustain.IDLE_WAITS, derived from the table).  A wait
sent under a reason the table does not know would silently keep its board.  A *wait site* is
stationary_reason_lint's (a ``return`` whose value resolves to the idle key '5', with the
``last_reason`` the same function set before it; or a call with the idle key and a ``reason=``).
Each reason shape of a wait site must be

* a row of ``reasons.WAIT_ROWS`` (``reasons.wait_row``), or
* sent off a dungeon floor (``reasons.SURFACE_WAIT_PREFIXES``: town, stores, Home, wilderness),
  where no dose is asked; these are counted, not checked.

A site whose reason the scanner cannot resolve (a helper's parameter, ``self.last_reason``) is
counted as unresolved and not checked.  The table itself is checked too: a known family, a rule,
producers that are modules of src/hengbot, ``haste_dose_replaces`` equal to ``idle`` (the owner's
「どの理由でも」), no surface reason as a row, no pattern twice.

``BASELINE`` may hold a finding's shape with its reason; it only shrinks (an entry no longer found
fails).  It is empty on 2026-12-10.  ``--sites`` lists every wait site with its verdict.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import stationary_reason_lint as stationary  # noqa: E402

from hengbot import reasons  # noqa: E402  -- reason_registry_lint put src on the path

POLICY_ROOT = stationary.POLICY_ROOT
LABEL = 'wait-registry-lint'
# shape -> reason it may stay without a row (shrink only).
BASELINE: dict[str, str] = {}


def verdict(shape: str) -> str:
    if reasons.wait_row(shape) is not None:
        return 'row'
    if reasons.surface_wait(shape):
        return 'surface'
    return 'missing'


def site_census(sites) -> tuple[list[str], Counter, Counter, set]:
    """(findings, surface sites per module, unresolved sites per module, baselined shapes used)."""
    findings, surface, unresolved, used = [], Counter(), Counter(), set()
    for module, line, _function, kind, shapes in sites:
        if kind != 'wait':
            continue
        if not shapes:
            unresolved[module] += 1
            continue
        for shape in sorted(shapes):
            answer = verdict(shape)
            if answer == 'surface':
                surface[module] += 1
            elif answer == 'missing':
                if shape in BASELINE:
                    used.add(shape)
                else:
                    findings.append(f'{module}.py:{line}: the idle key under {shape!r} has no row in '
                                    'reasons.WAIT_ROWS (add one with its family; haste_sustain reads it)')
    return findings, surface, unresolved, used


def table_findings(rows=None) -> list[str]:
    rows = reasons.WAIT_ROWS if rows is None else rows
    findings = []
    seen = Counter(row.pattern for row in rows)
    findings += [f'wait row {pattern!r} appears {count} times' for pattern, count in seen.items() if count > 1]
    for row in rows:
        if row.family not in reasons.WAIT_FAMILIES:
            findings.append(f'wait row {row.pattern!r}: unknown family {row.family!r}')
        if not row.rule.strip():
            findings.append(f'wait row {row.pattern!r}: no rule')
        if row.haste_dose_replaces != row.idle:
            findings.append(f'wait row {row.pattern!r}: haste_dose_replaces must equal idle '
                            '(owner 2026-12-10 「どの理由でも」)')
        if reasons.surface_wait(row.pattern):
            findings.append(f'wait row {row.pattern!r} is a surface reason (SURFACE_WAIT_PREFIXES)')
        for module in row.producers:
            if not (POLICY_ROOT / f'{module}.py').exists():
                findings.append(f'wait row {row.pattern!r}: producer {module!r} is no module of src/hengbot')
    return findings


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    sites = stationary.sites()
    if '--sites' in argv:
        for module, line, function, kind, shapes in sites:
            if kind == 'wait':
                answers = ','.join(f'{shape}={verdict(shape)}' for shape in sorted(shapes)) or '-=unresolved'
                print(f'{module}.py:{line}\t{function}\t{answers}')
        return 0
    findings, surface, unresolved, used = site_census(sites)
    findings += table_findings()
    findings += [f'BASELINE entry no longer found (remove it): {shape}' for shape in sorted(set(BASELINE) - used)]
    findings += [f'BASELINE entry {shape!r} has no reason' for shape, why in BASELINE.items() if not why.strip()]
    for finding in findings:
        print(f'{LABEL}: {finding}')
    replaced = sum(row.haste_dose_replaces for row in reasons.WAIT_ROWS)
    print(f'{LABEL}: {len(reasons.WAIT_ROWS)} wait row(s) ({replaced} replaced by the haste dose), '
          f'{sum(surface.values())} surface wait site(s), {sum(unresolved.values())} unresolved, '
          f'{len(findings)} finding(s)')
    return 1 if findings else 0


if __name__ == '__main__':
    raise SystemExit(main())
