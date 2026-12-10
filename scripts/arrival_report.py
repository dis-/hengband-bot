#!/usr/bin/env python3
"""Survival and death of the 50F+ arrivals, by level, maximum HP, speed, the way in and the first
decision's threat: the reader of arrival_record's ``arrivals.jsonl`` (record only, 2026-12-10).

    python scripts/arrival_report.py LIFE_DIR_OR_FILE [...]            # every arrival
    python scripts/arrival_report.py lives/ --min-depth 80 --max-depth 90 --dungeon 1

A directory is searched for ``arrivals.jsonl`` files (one per life's jsonlog).  An arrival is a
death when its line ends in ``death``; the still-open floor of a running life is not in the file.
Each table row: arrivals, deaths, the death rate, and the median game turns spent by the deaths
and by the survivals.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

FILE = "arrivals.jsonl"  # arrival_record.FILE (the script runs without the package)
DEATH = "death"
LEVEL_BANDS = ((38, "Lv<=38"), (41, "Lv39-41"), (44, "Lv42-44"), (47, "Lv45-47"), (None, "Lv48+"))
MAX_HP_BANDS = ((599, "mhp<600"), (799, "mhp600-799"), (999, "mhp800-999"), (None, "mhp1000+"))
SPEED_BANDS = ((9, "+<10"), (19, "+10-19"), (24, "+20-24"), (None, "+25+"))


def _band(value, bands) -> str:
    if value is None:
        return "?"
    for bound, name in bands:
        if bound is None or value <= bound:
            return name
    return bands[-1][1]


def threat(line: dict) -> str:
    """The first decision's hostiles: the worst of 即死, T1, awake, asleep, none."""
    hostiles = line.get("h") or {}
    if hostiles.get("id") or hostiles.get("idf"):
        return "instant-death"
    if hostiles.get("t1"):
        return "T1"
    if not hostiles.get("v") and not hostiles.get("s"):
        return "none"
    return "awake" if hostiles.get("aw") else "asleep"


SPLITS = {
    "level": lambda line: _band(line.get("lv"), LEVEL_BANDS),
    "max HP": lambda line: _band(line.get("mhp"), MAX_HP_BANDS),
    "permanent speed": lambda line: _band(line.get("sp"), SPEED_BANDS),
    "current speed": lambda line: _band(line.get("cs"), SPEED_BANDS),
    "arrived by": lambda line: line.get("how") or "?",
    "first-decision threat": threat,
}


def files(paths) -> list[Path]:
    found = []
    for name in paths:
        path = Path(name)
        if path.is_dir():
            found.extend(sorted(path.rglob(FILE)))
        elif path.exists():
            found.append(path)
    return found


def read(paths, *, min_depth=None, max_depth=None, dungeon=None) -> list[dict]:
    lines = []
    for path in files(paths):
        for text in path.read_text(encoding="utf-8").splitlines():
            try:
                line = json.loads(text)
            except ValueError:
                continue
            depth = line.get("d", 0)
            if min_depth is not None and depth < min_depth:
                continue
            if max_depth is not None and depth > max_depth:
                continue
            if dungeon is not None and line.get("dg") != dungeon:
                continue
            line["_life"] = str(path.parent)
            lines.append(line)
    return lines


def table(lines: list[dict], split) -> list[tuple]:
    """[(group, arrivals, deaths, rate %, median turns of the deaths, of the survivals)]."""
    groups: dict = {}
    for line in lines:
        groups.setdefault(split(line), []).append(line)
    rows = []
    for name in sorted(groups):
        group = groups[name]
        died = [line.get("gt") for line in group if line.get("end") == DEATH]
        lived = [line.get("gt") for line in group if line.get("end") != DEATH]
        rows.append((name, len(group), len(died), round(100 * len(died) / len(group), 2),
                     statistics.median([t for t in died if t is not None]) if died else None,
                     statistics.median([t for t in lived if t is not None]) if lived else None))
    return rows


def render(lines: list[dict]) -> str:
    out = [f"arrivals {len(lines)}, deaths {sum(1 for line in lines if line.get('end') == DEATH)}, "
           f"lives {len({line['_life'] for line in lines})}"]
    for title, split in SPLITS.items():
        out.append("")
        out.append(f"by {title}:")
        out.append(f"  {'group':<16}{'arrivals':>9}{'deaths':>8}{'rate%':>8}"
                   f"{'gt(death)':>11}{'gt(lived)':>11}")
        for name, count, deaths, rate, died_turns, lived_turns in table(lines, split):
            out.append(f"  {name:<16}{count:>9}{deaths:>8}{rate:>8}"
                       f"{str(died_turns):>11}{str(lived_turns):>11}")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--min-depth", type=int)
    parser.add_argument("--max-depth", type=int)
    parser.add_argument("--dungeon", type=int)
    args = parser.parse_args(argv)
    lines = read(args.paths, min_depth=args.min_depth, max_depth=args.max_depth,
                 dungeon=args.dungeon)
    print(render(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
