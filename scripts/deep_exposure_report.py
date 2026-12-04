"""Read the lives' Angband 50F+ exposure records and print the rates per million game turns.

Usage: python scripts/deep_exposure_report.py <directory> [--band 81-90]

Reads every ``life-summary.json`` under ``<directory>`` (copied from the server, e.g.
``~/hengbot-soak/n1-*/life-*/jsonlog/life-summary.json``; any other ``*.json`` whose top level
has a ``deep_exposure`` block is read too, but ``life-end.json`` holds a copy of the summary
under ``summary`` and is not read).  Each file is one life; a life copied twice is counted
twice, so copy one summary per life.

Prints per band and bucket (deep_exposure ``bucket``) the exposure in million game turns, the
counts and their rates, then per band the exact Poisson rate ratios between the speed buckets
and between the level buckets (the haste and the other split summed), with a 95% interval
(the conditional binomial: given n = a + b events, a ~ Binomial(n, Ta RR / (Ta RR + Tb)),
Clopper-Pearson on the proportion).  Pure Python, no dependencies.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hengbot.deep_exposure import (  # noqa: E402
    BANDS, COUNTERS, ESCAPE_KINDS, LEVEL_BUCKETS, SPEED_BUCKETS,
)

EVENTS = ("instant_death", "big_hits", "escapes", "arrivals_exposed")
CONFIDENCE = 0.95


def load(directory: Path) -> list:
    """The ``deep_exposure`` blocks of the lives under ``directory`` (path, block)."""
    found = []
    for path in sorted(directory.rglob("*.json")):
        try:
            stored = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(stored, dict) and isinstance(stored.get("deep_exposure"), dict):
            found.append((path, stored["deep_exposure"]))
    return found


def _empty() -> dict:
    row = {name: 0 for name in COUNTERS}
    row["escapes"] = {kind: 0 for kind in ESCAPE_KINDS}
    row["deaths"] = 0
    return row


def _add(total: dict, row: dict) -> None:
    for name in COUNTERS:
        total[name] += int(row.get(name, 0))
    for kind, count in (row.get("escapes") or {}).items():
        total["escapes"][kind] = total["escapes"].get(kind, 0) + int(count)
    total["deaths"] += int(row.get("deaths", 0))


def merge(blocks) -> dict:
    """band -> bucket -> summed row (deaths counted into their band and bucket)."""
    merged: dict = {}
    for block in blocks:
        for band, buckets in (block.get("rows") or {}).items():
            for name, row in (buckets or {}).items():
                _add(merged.setdefault(band, {}).setdefault(name, _empty()), row)
        for death in block.get("deaths") or ():
            target = merged.setdefault(death.get("band"), {}).setdefault(death.get("bucket"),
                                                                        _empty())
            target["deaths"] += 1
    return merged


def events(row: dict, name: str) -> int:
    if name == "escapes":
        return sum(row["escapes"].values())
    return row[name]


# -- the exact interval ------------------------------------------------------------------------

def _binomial_cdf(k: int, n: int, p: float) -> float:
    """P(X <= k), X ~ Binomial(n, p)."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0
    log_p, log_q = math.log(p), math.log1p(-p)
    total = 0.0
    for i in range(k + 1):
        total += math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                          + i * log_p + (n - i) * log_q)
    return min(1.0, total)


def _solve(function, target: float) -> float:
    """p in [0, 1] with function(p) = target, function decreasing in p (bisection)."""
    low, high = 0.0, 1.0
    for _ in range(200):
        middle = (low + high) / 2
        if function(middle) > target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def clopper_pearson(k: int, n: int, confidence: float = CONFIDENCE) -> tuple:
    """The exact interval of a binomial proportion with ``k`` of ``n``."""
    alpha = 1.0 - confidence
    # P(X >= k | lower) = alpha/2 and P(X <= k | upper) = alpha/2; both CDFs fall as p grows.
    lower = 0.0 if k == 0 else _solve(lambda p: _binomial_cdf(k - 1, n, p), 1 - alpha / 2)
    upper = 1.0 if k == n else _solve(lambda p: _binomial_cdf(k, n, p), alpha / 2)
    return lower, upper


def rate_ratio(a: int, exposure_a: float, b: int, exposure_b: float,
               confidence: float = CONFIDENCE) -> tuple | None:
    """(ratio, lower, upper) of the rate a/exposure_a to b/exposure_b, exact; None without an
    event or an exposure.  An infinite bound is ``math.inf``."""
    n = a + b
    if n == 0 or exposure_a <= 0 or exposure_b <= 0:
        return None
    lower_p, upper_p = clopper_pearson(a, n, confidence)
    scale = exposure_b / exposure_a

    def ratio(p):
        return math.inf if p >= 1.0 else p / (1.0 - p) * scale
    point = math.inf if b == 0 else (a / exposure_a) / (b / exposure_b)
    return point, ratio(lower_p), ratio(upper_p)


# -- the tables --------------------------------------------------------------------------------

def _million(turns: int) -> float:
    return turns / 1_000_000


def _rate(count: int, turns: int) -> str:
    return "-" if turns <= 0 else f"{count / _million(turns):.2f}"


def _split(merged_band: dict, part: int) -> dict:
    """The band's rows summed by one part of the bucket key (0 speed, 2 level)."""
    summed: dict = {}
    for name, row in merged_band.items():
        _add(summed.setdefault(str(name).split("|")[part], _empty()), row)
    return summed


def _format_ratio(result) -> str:
    if result is None:
        return "-"
    return "  ".join(("inf" if value == math.inf else f"{value:.2f}") for value in result)


def report(merged: dict, lives: int, only_band: str | None = None) -> str:
    lines = [f"lives read: {lives}"]
    columns = ("Mturns", "dec", "inst_death", "big_hit", "escape", "arrive", "arr_exp", "death")
    for _deepest, band in BANDS:
        if only_band and band != only_band or band not in merged:
            continue
        lines.append("")
        lines.append(f"== {band}F  (rate per million game turns in brackets)")
        lines.append(f"{'bucket':24}" + "".join(f"{column:>16}" for column in columns))
        for name in sorted(merged[band]):
            row = merged[band][name]
            turns = row["game_turns"]
            cells = [f"{_million(turns):.3f}", str(row["decisions"])]
            for event in ("instant_death", "big_hits", "escapes"):
                count = events(row, event)
                cells.append(f"{count} [{_rate(count, turns)}]")
            cells.append(str(row["arrivals"]))
            cells.append(f"{row['arrivals_exposed']}/{row['arrivals']}")
            cells.append(f"{row['deaths']} [{_rate(row['deaths'], turns)}]")
            lines.append(f"{name:24}" + "".join(f"{cell:>16}" for cell in cells))
            escapes = {kind: count for kind, count in row["escapes"].items() if count}
            if escapes:
                lines.append(f"{'':24}escapes: {escapes}")
        for part, buckets, label in ((0, SPEED_BUCKETS, "speed"), (2, LEVEL_BUCKETS, "level")):
            summed = _split(merged[band], part)
            names = [name for _bound, name in buckets if name in summed]
            if len(names) < 2:
                continue
            lines.append(f"-- rate ratio by {label} (ratio  lower  upper, {CONFIDENCE:.0%} exact)")
            for event in ("instant_death", "big_hits", "escapes", "deaths"):
                for index, first in enumerate(names):
                    for second in names[index + 1:]:
                        a, b = summed[first], summed[second]
                        result = rate_ratio(events(a, event) if event != "deaths" else a["deaths"],
                                            _million(a["game_turns"]),
                                            events(b, event) if event != "deaths" else b["deaths"],
                                            _million(b["game_turns"]))
                        lines.append(f"   {event:14} {first:>7} / {second:<7} {_format_ratio(result)}")
    return "\n".join(lines)


def first_entries(found) -> str:
    lines = ["", "first entry per band (life: level, max HP, permanent speed +N)"]
    for path, block in found:
        entries = block.get("first_entry") or {}
        cells = [f"{band} L{row.get('level')} HP{row.get('max_hp')} s+{row.get('speed_plus')}"
                 for _deepest, band in BANDS for row in [entries.get(band)] if row]
        if cells:
            lines.append(f"  {path.parent.parent.name if path.parent.name == 'jsonlog' else path.name}: "
                         + "; ".join(cells))
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--band", help="one band only, e.g. 81-90")
    args = parser.parse_args(argv)
    found = load(args.directory)
    print(report(merge(block for _path, block in found), len(found), args.band))
    print(first_entries(found))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
