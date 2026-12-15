#!/usr/bin/env python3
"""MAINTAINABILITY.md 10 (owner 2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」):
a DECISIONS.md row from ``START`` on that names an 80F+ depth must name, after ``deep_metrics:``,
at least one metric of scripts/deep_metrics.py (the row of its table) it is expected to move.

Report tier (ops/check.py ``LINT_TIERS``): a finding is printed and never blocks a landing; the
row is fixed by the supervisor who wrote it.  Exit 1 when there is a finding.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "2026-12-16"   # the rows after the day of the rule
MARK = "deep_metrics:"
# 80F-100F written as a depth (80F, 85F, 80〜90F, 100F); 50F+ and 8F are not.
DEEP = re.compile(r"(?<![0-9])(?:[89][0-9]|100)F")


def metric_names() -> tuple:
    sys.path.insert(0, str(ROOT / "scripts"))
    import deep_metrics
    return tuple(deep_metrics.metrics(deep_metrics.Group()))


def findings(text: str, names) -> list:
    found = []
    for row in text.splitlines():
        cells = row.split("|")
        if len(cells) < 3 or not re.fullmatch(r"\s*\d{4}-\d{2}-\d{2}\s*", cells[1]):
            continue
        date, body = cells[1].strip(), "|".join(cells[2:])
        if date < START or not DEEP.search(body):
            continue
        if MARK not in body:
            found.append(f"{date}: an 80F+ row without '{MARK}': {body.strip()[:80]}")
        elif not any(name in body.split(MARK, 1)[1] for name in names):
            found.append(f"{date}: '{MARK}' names no deep_metrics row: {body.strip()[:80]}")
    return found


def main() -> int:
    found = findings((ROOT / "DECISIONS.md").read_text(encoding="utf-8"), metric_names())
    for line in found:
        print(line)
    print(f"deep_metrics_rule_lint: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
