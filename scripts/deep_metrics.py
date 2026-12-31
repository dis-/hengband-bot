#!/usr/bin/env python3
"""The 80F+ metrics an 80F+ decision change is judged by: the reader of the 50F+ arrival lines
(arrival_record ``arrivals.jsonl``, its slot copy ``deep-metrics/life-NNN-arrivals.jsonl``).
Read only, standard library only, one line in memory at a time.

Owner 2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」 (MAINTAINABILITY.md 10):
every change to an 80F+ decision names the metrics below it should move, and is followed by a
before/after run of this script.

    python scripts/deep_metrics.py ~/hengbot-soak/n1-b ~/hengbot-soak/n1-e --by build
    python scripts/deep_metrics.py ~/hengbot-soak --split bot-0bc441724        # before/after a build
    python scripts/deep_metrics.py ~/hengbot-soak --split 2026-12-15T12:00 --json
    python scripts/deep_metrics.py n1-b-life-458-arrivals.jsonl --by life --below-gate

Inputs: files (``*arrivals.jsonl``), slot roots (``<slot>/life-NNN/jsonlog/arrivals.jsonl``,
``<slot>/deep-metrics/life-NNN-arrivals.jsonl``) or the soak root (its ``n1-*`` slots).  A life
found twice (its own file and the slot copy) is read once, from the larger file.  A line without
``b`` (before 2026-12-15) takes the build of the slot's events.jsonl line in force at its time
(the runner logs ``build`` on every event), else ``?``.

Filters: ``--dungeon`` (default 1 Angband; ``any``), ``--min-depth`` / ``--max-depth`` (default
80-90), ``--below-gate`` (permanent speed below +25, the 91F gate), ``--since`` / ``--until``
(epoch or local ``YYYY-MM-DD[THH:MM]``), ``--build`` (comma list).  Grouping: ``--by``
build | day | life | slot | all (default all), or ``--split BUILD_OR_TIME`` (before / after: the
first line of that build, or that time), which prints both columns and the difference.

Hours are the spans from an arrival to the life's next 50F+ arrival (town trips included); a
span over ``SPAN_CAP_SECONDS`` (a stop, a suspended runner) is left out with its floor.  A metric
whose fields a line does not have (old lines) is ``n/a``, never 0.

Reading a difference (``mark``): ``?`` a side's sample is too small to read (fewer than
``MIN_FLOORS`` floors for a per-floor number, a denominator under ``MIN_COUNT`` for a share, fewer
than ``MIN_HOURS`` hours for a rate per hour, fewer than ``MIN_COUNT`` items or hunts); ``*`` the
difference is over twice its standard error (per-floor means: the sample variance; shares:
binomial; floors per hour: Poisson); blank: within the noise.  No other test is claimed.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ARRIVALS = "arrivals.jsonl"     # arrival_record.FILE (the script runs without the package)
COPY_DIRECTORY = "deep-metrics"  # deep_metrics_copy.DIRECTORY
EVENTS = "events.jsonl"
SPEED_GATE = 25        # the 91F gate's permanent +25 (owner 2026-12-08, deep_admission)
SPAN_CAP_SECONDS = 7200
MIN_FLOORS = 50
MIN_COUNT = 20
MIN_HOURS = 3.0
TOP = 6
# A crowded stair arrival (deep-drained-con-arrival-1217): reached by stairs with at least
# CROWD_SEEN hostiles in view and CROWD_IN_FIRE of them with a line of fire on the first decision
# (arrival_record ``h`` ``v`` / ``lof``).  Measured 2026-12-17 on the deep-keep arrival lines of nine
# lives (3,098 80F+ stair arrivals): 91 such arrivals; the lowest HP below CROWD_LOW_HP on 0 of 28
# left by the up stair underfoot, 4 of 21 teleported from first, 8 of 22 *Destruction* first.
CROWD_SEEN = 20
CROWD_IN_FIRE = 5
CROWD_LOW_HP = 0.8
# The arrival line's ``hf`` parts summed (hunted_fetch ``report``; ``er`` / ``ep`` / ``eb`` / ``vn``
# from hunted-fetch-abandon-1222 on; ``cs`` / ``cf`` / ``ce`` / ``ch`` / ``cm``: the uses held for a
# hunted item, from hunted-item-own-cast-0101 on, only where one was held).
HUNTED_PARTS = ("kn", "fe", "ab", "er", "ep", "eb", "vn", "cs", "cf", "ce", "ch", "cm")
_FILE = re.compile(r"^(?:(?P<slot>.+?)-)?(?P<life>life-\d+)-arrivals\.jsonl$")


# -- inputs ------------------------------------------------------------------------------------
def _identity(path: Path) -> tuple[str, str]:
    """(slot, life) of an arrivals file."""
    if path.name == ARRIVALS:
        life = path.parent.parent
        return life.parent.name, life.name
    match = _FILE.match(path.name)
    if match is None:
        return path.parent.name, path.stem
    slot = match.group("slot")
    if not slot:
        slot = path.parent.parent.name if path.parent.name == COPY_DIRECTORY else path.parent.name
    return slot, match.group("life")


def discover(paths) -> tuple[list, dict]:
    """[(slot, life, path)] (one file per life, the larger) and {slot: events.jsonl path}."""
    chosen: dict = {}
    events: dict = {}
    for raw in paths:
        root = Path(raw).expanduser()
        if root.is_file():
            candidates = [root]
        else:
            candidates = []
            for pattern in ("*arrivals.jsonl", "life-*/jsonlog/arrivals.jsonl",
                            f"{COPY_DIRECTORY}/*-arrivals.jsonl",
                            "*/life-*/jsonlog/arrivals.jsonl",
                            f"*/{COPY_DIRECTORY}/*-arrivals.jsonl"):
                candidates.extend(root.glob(pattern))
            for found in [root / EVENTS, *root.glob(f"*/{EVENTS}")]:
                if found.is_file():
                    events[found.parent.name] = found
        for path in candidates:
            slot, life = _identity(path)
            size = path.stat().st_size
            if (slot, life) not in chosen or size > chosen[(slot, life)][1]:
                chosen[(slot, life)] = (path, size)
    return sorted((slot, life, path) for (slot, life), (path, _size) in chosen.items()), events


def _epoch(text: str) -> float | None:
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z").timestamp()
    except (TypeError, ValueError):
        return None


def build_timeline(path: Path) -> tuple[list, list]:
    """The slot's builds in force: ([epoch...], [build...]) at each change (events.jsonl)."""
    times, builds = [], []
    with path.open(encoding="utf-8", errors="replace") as stream:
        for text in stream:
            if '"build"' not in text:
                continue
            try:
                row = json.loads(text)
            except ValueError:
                continue
            at, build = _epoch(row.get("time")), row.get("build")
            if at is None or not build or (builds and builds[-1] == build):
                continue
            times.append(at)
            builds.append(build)
    return times, builds


def _raw_lines(path: Path):
    with path.open(encoding="utf-8", errors="replace") as stream:
        for text in stream:
            try:
                line = json.loads(text)
            except ValueError:
                continue
            if isinstance(line, dict) and "w" in line and "d" in line:
                yield line


def arrival_of(line: dict) -> tuple:
    """One arrival: its game turn and floor (``t``, ``dg``, ``d``)."""
    return line.get("t"), line.get("dg"), line.get("d")


def lines_of(path: Path):
    """The file's lines, one per arrival: after a restart the open line is written again with
    the same arrival turn and floor (about 1% of the lines, supervisor 2026-12-16); only the last
    written one (the closed line, with the whole floor) is read.  No other arrival comes between
    the two (the restart goes on on the same floor), so the order holds.  Two passes; only the
    arrivals' keys are held."""
    last: dict = {}
    for number, line in enumerate(_raw_lines(path)):
        last[arrival_of(line)] = number
    for number, line in enumerate(_raw_lines(path)):
        if last[arrival_of(line)] == number:
            yield line


def parse_time(text: str | None) -> float | None:
    if text is None:
        return None
    if re.fullmatch(r"\d{9,}", text):
        return float(text)
    for layout in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return time.mktime(time.strptime(text, layout))
        except ValueError:
            continue
    return None


def crowded_stair_arrival(line: dict) -> bool:
    """An arrival by stairs into a crowd with lines of fire (``CROWD_SEEN`` / ``CROWD_IN_FIRE``)."""
    hostiles = line.get("h") or {}
    return (line.get("how") in ("stairs_up", "stairs_down")
            and hostiles.get("v", 0) >= CROWD_SEEN and (hostiles.get("lof") or 0) >= CROWD_IN_FIRE)


# -- one group's sums ---------------------------------------------------------------------------
class Group:
    def __init__(self) -> None:
        self.floors = 0
        self.lives: set = set()
        self.span_floors = 0
        self.seconds = 0.0
        self.sums: Counter = Counter()     # name -> sum
        self.squares: Counter = Counter()  # name -> sum of squares (per-floor numbers)
        self.counts: Counter = Counter()   # name -> floors that carry the field
        self.tables: dict = defaultdict(Counter)
        self.trips: list = []
        self.speed: dict = {}              # (slot, life) -> [first sp, last sp, floors]
        self.hunts: list = []              # (floors, hours)
        self.waits: list = []              # finale wait hours (95F -> 99F)

    def per_floor(self, name: str, value) -> None:
        value = float(value or 0)
        self.sums[name] += value
        self.squares[name] += value * value
        self.counts[name] += 1

    def add(self, key, line: dict, span: float | None, trip: float | None) -> None:
        new = "b" in line   # the 2026-12-15 build: absent tally keys are zeros
        self.floors += 1
        self.lives.add(key)
        if span is not None:
            self.span_floors += 1
            self.seconds += span
            self.sums["pk spanned"] += line.get("pk") or 0
        if "gt" in line:
            self.per_floor("gt", line["gt"])
        for name in ("dec", "k", "pk"):
            self.per_floor(name, line.get(name))
        self.per_floor("idle", not line.get("k") and not line.get("pk"))
        casts = (line.get("esc") or {}).get("destruction", 0)
        self.per_floor("casts", casts)
        if new and span is not None:
            # The hours of the lines that carry the floor tallies (``gd``): the rate's denominator.
            self.sums["tally seconds"] += span
        seek = line.get("ds")
        if isinstance(seek, dict):
            self.counts["ds"] += 1
            for part in ("st", "re", "ki", "ab"):
                self.sums[f"ds.{part}"] += seek.get(part, 0)
            for why, count in (seek.get("why") or {}).items():
                self.tables["drop seek abandon reason"][why] += count
            if "rs" in seek:  # dropper-walk-loss-0101 on
                self.counts["ds.rs"] += 1
                for part in ("rs", "rx"):
                    self.sums[f"ds.{part}"] += seek[part]
        if new:
            self.per_floor("powered", line.get("dp", 0))
            self.per_floor("ordinary", casts - line.get("dp", 0))
            self.sums["pl"] += line.get("pl", 0)
            # n1e-022-destruction-burn-1221: the failed casts and the uses on a landed use's survivors.
            self.per_floor("df", line.get("df", 0))
            self.per_floor("dr", line.get("dr", 0))
            # destruction-reserve-recall-1221: the reserve returns and the uses they left.
            self.sums["ru.n"] += "ru" in line
            self.sums["ru.u"] += line.get("ru", 0)
            self.per_floor("ws", line.get("ws", 0))
            # digging-sound-1219: the wall-digging sound boards and the decisions they made.
            self.per_floor("wd.h", (line.get("wd") or {}).get("h", 0))
            self.sums["wd.a"] += (line.get("wd") or {}).get("a", 0)
            for name in ("sv", "sn"):
                self.sums[name] += line.get(name, 0)
            for field, parts in (("jw", "spe"), ("gd", "nkeu"), ("hf", HUNTED_PARTS)):
                for part in parts:
                    self.sums[f"{field}.{part}"] += (line.get(field) or {}).get(part, 0)
                self.counts[field] += 1
        elif line.get("hf"):
            for part in HUNTED_PARTS:
                self.sums[f"hf.{part}"] += line["hf"].get(part, 0)
        # fit-dropper-spared-1222 (dropper_spare ``fs``): the non-urgent uses moved or held for a good
        # dropper; written only once not empty: a 2026-12-15+ line without it is a floor with none
        # (lines of builds before this one read as none too: compare with --split on the build).
        if new:
            spare = line.get("fs") or {}
            self.counts["fs"] += 1
            for part in ("s", "m", "h"):
                self.sums[f"fs.{part}"] += spare.get(part, 0)
            for why, count in (spare.get("e") or {}).items():
                self.tables["dropper spare end"][why] += count
        loot = line.get("lo")
        if isinstance(loot, dict):
            self.counts["lo"] += 1
            self.sums["lo.s"] += loot.get("s", 0)
            self.sums["lo.e"] += loot.get("e", 0)
            self.sums["lo.pk"] += line.get("pk", 0)
        hunted = line.get("hf") or {}
        if "er" in hunted:
            self.sums["hf.fk"] += hunted.get("kn", 0)
        if hunted.get("cw"):
            self.tables["hunted cast held end"][hunted["cw"]] += 1
        if hunted.get("ab"):
            # hunted-fetch-abandon-1222: the erased and vanished ones apart from the reason the
            # fetch last declined (they were not left at the leave).
            fates = {"(erased by own cast)": hunted.get("er", 0), "(vanished)": hunted.get("vn", 0)}
            left = hunted["ab"] - sum(fates.values())
            if left > 0:
                self.tables["abandon reason"][hunted.get("why") or "(walking/left)"] += left
            for name, count in fates.items():
                if count:
                    self.tables["abandon reason"][name] += count
        if crowded_stair_arrival(line):
            self.sums["crowd"] += 1
            self.sums["crowd.low"] += (line.get("mh", 1.0) < CROWD_LOW_HP)
            self.sums["crowd.recall"] += line.get("end") in ("recall", "death")
        self.tables["end"][line.get("end") or "?"] += 1
        if line.get("end") == "recall":
            self.tables["recall leave reason"][line.get("lr") or "?"] += 1
            # Lines before 2026-12-14 carry neither (arrival_record ``rt`` / ``rd``).
            recorded = "rt" in line or "rd" in line
            self.tables["return trigger"][(line.get("rt") or {}).get("tr") or (
                "(no return latch)" if recorded else "(not recorded)")] += 1
            self.tables["recall read by"][(line.get("rd") or {}).get("r") or (
                "(none)" if recorded else "(not recorded)")] += 1
        else:
            self.tables["leave reason"][line.get("lr") or "?"] += 1
        if trip is not None:
            self.trips.append(trip)
        if line.get("sp") is not None:
            row = self.speed.setdefault(key, [line["sp"], line["sp"], 0])
            row[1] = line["sp"]
            row[2] += 1


def _mean(group: Group, name: str):
    n = group.counts[name]
    if not n:
        return None
    mean = group.sums[name] / n
    variance = max(0.0, group.squares[name] / n - mean * mean) * n / max(1, n - 1)
    return mean, math.sqrt(variance / n), n, n < MIN_FLOORS


def _share(part: float, whole: float, small_whole=MIN_COUNT):
    if not whole:
        return None
    p = part / whole
    return p, math.sqrt(max(p * (1 - p), 0.0) / whole), whole, whole < small_whole


def metrics(group: Group) -> dict:
    """{name: (value, standard error or None, sample, small) or None (n/a)}."""
    out: dict = {}
    hours = group.seconds / 3600
    out["floors per hour"] = ((group.span_floors / hours, math.sqrt(group.span_floors) / hours,
                               round(hours, 1), hours < MIN_HOURS) if hours > 0 else None)
    for label, name in (("decisions per floor", "dec"), ("kills per floor", "k"),
                        ("pickups per floor", "pk"), ("share no kill no pickup", "idle"),
                        ("casts per floor (all)", "casts"), ("casts per floor ordinary", "ordinary"),
                        ("casts per floor powered", "powered"), ("on-floor seconds per floor", "ws"),
                        ("game turns per floor", "gt")):
        out[label] = _mean(group, name)
    # early-recall-1218: the powered uses followed within 80 decisions by a LEAVE verdict
    # (deep_floor_tally ``pl``), of the powered uses (``dp``) of the lines that carry the tallies.
    out["powered uses followed by a leave %"] = (
        _share(group.sums["pl"], group.sums["powered"]) if group.counts["powered"] else None)
    # digging-sound-1219 (deep_floor_tally ``wd``): the boards with a wall-digging sound per floor, and
    # the decisions those sounds made per sound board (lines from the 2026-12-19 build only: n/a before).
    out["wall-digging sound boards per floor"] = _mean(group, "wd.h") if group.sums["wd.h"] else None
    out["decisions per wall-digging sound board"] = (
        (group.sums["wd.a"] / group.sums["wd.h"], None, group.sums["wd.h"], group.sums["wd.h"] < MIN_COUNT)
        if group.sums["wd.h"] else None)
    out["pickups per hour"] = ((group.sums["pk spanned"] / hours,
                                math.sqrt(group.sums["pk spanned"]) / hours, round(hours, 1),
                                hours < MIN_HOURS) if hours > 0 else None)
    # The town round trips (recall-ended floors: from the floor's last decision to the next 50F+
    # arrival) of the spans' time; Poisson-free, no error is claimed.
    out["time in town %"] = ((sum(group.trips) / group.seconds, None, round(hours, 1),
                              hours < MIN_HOURS) if group.seconds > 0 else None)
    out["deaths per 100 floors"] = ((100 * group.tables["end"]["death"] / group.floors,
                                     100 * math.sqrt(group.tables["end"]["death"]) / group.floors,
                                     group.floors, group.floors < MIN_FLOORS)
                                    if group.floors else None)
    seen = group.sums["lo.s"] if group.counts["lo"] else 0
    if group.counts["lo"] and seen:
        picked = min(group.sums["lo.pk"], seen)
        erased = min(group.sums["lo.e"], seen - picked)
        out["items seen per floor"] = (seen / group.counts["lo"], None, group.counts["lo"],
                                       group.counts["lo"] < MIN_FLOORS)
        out["items picked %"] = _share(picked, seen)
        out["items erased by own cast %"] = _share(erased, seen)
        out["items left %"] = _share(seen - picked - erased, seen)
    else:
        for label in ("items seen per floor", "items picked %", "items erased by own cast %",
                      "items left %"):
            out[label] = None
    jewels = group.sums["jw.s"]
    for label, part in (("rings+amulets picked %", "p"), ("rings+amulets erased %", "e")):
        out[label] = _share(group.sums[f"jw.{part}"], jewels) if group.counts["jw"] else None
    out["rings+amulets left %"] = (_share(jewels - group.sums["jw.p"] - group.sums["jw.e"], jewels)
                                   if group.counts["jw"] else None)
    known = group.sums["hf.kn"]
    hunted_seen = group.counts["hf"] or known
    out["hunted known"] = (known, None, known, known < 5) if hunted_seen else None
    out["hunted fetched %"] = _share(group.sums["hf.fe"], known, 5) if hunted_seen else None
    out["hunted abandoned %"] = _share(group.sums["hf.ab"], known, 5) if hunted_seen else None
    # hunted-fetch-abandon-1222: the abandoned ones' fates, from the lines that carry them (``er``).
    fated = group.sums["hf.fk"]
    for label, part in (("hunted erased by own cast %", "er"), ("hunted erased beside a monster %", "eb"),
                        ("hunted vanished %", "vn")):
        out[label] = _share(group.sums[f"hf.{part}"], fated, 5) if fated else None
    # hunted-item-own-cast-0101: the hunted items a non-urgent *Destruction* was held for, and what
    # became of them (the rest: left on the floor, or taken by a monster).
    held = group.sums["hf.cs"]
    out["hunted cast held"] = (held, None, held, held < 5) if hunted_seen else None
    for label, part in (("hunted cast held then fetched %", "cf"),
                        ("hunted cast held then erased %", "ce")):
        out[label] = _share(group.sums[f"hf.{part}"], held, 5) if held else None
    out["hunted cast held decisions each"] = (
        ((group.sums["hf.ch"] + group.sums["hf.cm"]) / held, None, held, held < 5) if held else None)
    droppers = group.sums["gd.n"]
    out["good droppers per floor"] = ((droppers / group.counts["gd"], None, group.counts["gd"],
                                       group.counts["gd"] < MIN_FLOORS) if group.counts["gd"] else None)
    for label, part in (("good droppers killed %", "k"), ("good droppers erased %", "e")):
        out[label] = _share(group.sums[f"gd.{part}"], droppers) if group.counts["gd"] else None
    # fit-dropper-spared-1222: ``u`` the ones counted erased and shown alive later on the visit, taken
    # out of ``e`` from that build; e + u is the reading of the lines before it (comparable across).
    out["good droppers erased (old reading) %"] = (
        _share(group.sums["gd.e"] + group.sums["gd.u"], droppers) if group.counts["gd"] else None)
    out["good droppers counted erased then shown %"] = (
        _share(group.sums["gd.u"], group.sums["gd.e"] + group.sums["gd.u"])
        if group.counts["gd"] and group.sums["gd.e"] + group.sums["gd.u"] else None)
    for label, part in (("dropper spare scenes per floor", "s"),
                        ("dropper spare moved decisions per floor", "m"),
                        ("dropper spare held decisions per floor", "h")):
        out[label] = ((group.sums[f"fs.{part}"] / group.counts["fs"], None, group.counts["fs"],
                       group.counts["fs"] < MIN_FLOORS) if group.counts["fs"] else None)
    tally_hours = group.sums["tally seconds"] / 3600
    killed = group.sums["gd.k"]
    out["good droppers killed per hour"] = (
        (killed / tally_hours, math.sqrt(killed) / tally_hours, round(tally_hours, 1),
         tally_hours < MIN_HOURS) if group.counts["gd"] and tally_hours > 0 else None)
    started = group.sums["ds.st"]
    out["drop seek started per floor"] = ((started / group.counts["ds"], None, group.counts["ds"],
                                          group.counts["ds"] < MIN_FLOORS)
                                         if group.counts["ds"] else None)
    for label, part in (("drop seek reached %", "re"), ("drop seek killed %", "ki"),
                        ("drop seek abandoned %", "ab")):
        out[label] = _share(group.sums[f"ds.{part}"], started) if group.counts["ds"] else None
    out["drop seek unfit %"] = (_share(group.tables["drop seek abandon reason"]["unfit"], started)
                                if group.counts["ds"] else None)
    for label, part in (("drop seek restarts per floor", "rs"),
                        ("shots before summoner retreat per floor", "rx")):
        out[label] = ((group.sums[f"ds.{part}"] / group.counts["ds.rs"], None, group.counts["ds.rs"],
                       group.counts["ds.rs"] < MIN_FLOORS) if group.counts["ds.rs"] else None)
    steps = group.sums["sv"] + group.sums["sn"]
    out["steps on walked cells %"] = _share(group.sums["sv"], steps) if group.counts["jw"] else None
    out["recall-ended floors %"] = _share(group.tables["end"]["recall"], group.floors)
    out["crowded stair arrivals below 80% HP %"] = _share(group.sums["crowd.low"], group.sums["crowd"])
    out["crowded stair arrivals ended by recall or death %"] = _share(
        group.sums["crowd.recall"], group.sums["crowd"])
    # The floors left by the stuck escapes' Recall (``stuck:deep-recall`` and the other ``stuck:``
    # triggers), of all floors (stuck-recall-open-floor-1217: n1-a 27% at 50F+).
    out["stuck-ended floors %"] = _share(
        sum(count for trigger, count in group.tables["return trigger"].items()
            if trigger.startswith("stuck")), group.floors)
    out["stuck-deep-recall-ended floors %"] = _share(
        group.tables["return trigger"]["stuck:deep-recall"], group.floors)
    # destruction-reserve-recall-1221: the floors left by the *Destruction* reserve's return and by the
    # 11-14 means-spent return (0 uses left), of all floors; the uses the reserve returns left.
    out["destruction-reserve-ended floors %"] = _share(
        group.tables["return trigger"]["destruction-reserve"], group.floors)
    out["means-spent-ended floors %"] = _share(
        group.tables["return trigger"]["emergency-destruction-means-spent"], group.floors)
    reserved = group.sums["ru.n"]
    out["uses left at reserve return (mean)"] = (
        (group.sums["ru.u"] / reserved, None, reserved, reserved < MIN_COUNT) if reserved else None)
    trips = group.trips
    out["town round trip seconds (median)"] = ((statistics.median(trips), None, len(trips),
                                               len(trips) < 5) if trips else None)
    climbed = sum(row[2] for row in group.speed.values())
    gained = sum(row[1] - row[0] for row in group.speed.values())
    out["permanent speed per 100 floors"] = ((100 * gained / climbed, None, climbed,
                                             climbed < MIN_FLOORS) if climbed else None)
    if group.hunts:
        out["hunt floors 80F->+25 (median)"] = (statistics.median(h[0] for h in group.hunts), None,
                                                len(group.hunts), len(group.hunts) < 5)
        out["hunt hours 80F->+25 (median)"] = (statistics.median(h[1] for h in group.hunts), None,
                                               len(group.hunts), len(group.hunts) < 5)
    else:
        out["hunt floors 80F->+25 (median)"] = out["hunt hours 80F->+25 (median)"] = None
    waits = group.waits
    out["finale wait hours 95F->99F (median)"] = ((statistics.median(waits), None, len(waits),
                                                   len(waits) < 5) if waits else None)
    return out


# -- reading -------------------------------------------------------------------------------------
class Reader:
    def __init__(self, options) -> None:
        self.options = options
        self.dungeon = None if str(options.dungeon) == "any" else int(options.dungeon)
        self.since = parse_time(options.since)
        self.until = parse_time(options.until)
        self.builds = set(options.build.split(",")) if options.build else None
        self.timelines: dict = {}

    def build_of(self, slot: str, line: dict, events: dict) -> str:
        if line.get("b"):
            return line["b"]
        if slot not in events:
            return "?"
        if slot not in self.timelines:
            self.timelines[slot] = build_timeline(events[slot])
        times, builds = self.timelines[slot]
        index = bisect.bisect_right(times, line["w"]) - 1
        return builds[index] if index >= 0 else "?"

    def selected(self, line: dict, build: str) -> bool:
        options = self.options
        if self.dungeon is not None and line.get("dg") != self.dungeon:
            return False
        if not options.min_depth <= line.get("d", 0) <= options.max_depth:
            return False
        if options.below_gate and (line.get("sp") or 0) >= SPEED_GATE:
            return False
        return self.in_window(line, build)

    def in_window(self, line: dict, build: str) -> bool:
        if self.since is not None and line["w"] < self.since:
            return False
        if self.until is not None and line["w"] >= self.until:
            return False
        return self.builds is None or build in self.builds

    def walk(self, files, events):
        """Each line of each life with its build, span to the next arrival and town trip."""
        for slot, life, path in files:
            previous = None
            for line in lines_of(path):
                if previous is not None:
                    yield slot, life, previous, *self._after(previous, line)
                previous = line
            if previous is not None:
                yield slot, life, previous, None, None, None

    @staticmethod
    def _after(line: dict, following: dict):
        span = following["w"] - line["w"]
        span = span if 0 < span <= SPAN_CAP_SECONDS else None
        trip = None
        if line.get("end") == "recall" and "ws" in line and span is not None:
            trip = max(0.0, following["w"] - (line["w"] + line["ws"]))
        return span, trip, following


def split_time(reader: Reader, files, events, value: str) -> float | None:
    at = parse_time(value)
    if at is not None:
        return at
    first = None
    for slot, _life, path in files:
        for line in lines_of(path):
            if reader.build_of(slot, line, events) == value:
                first = line["w"] if first is None else min(first, line["w"])
                break
    return first


def collect(options) -> tuple[dict, dict]:
    files, events = discover(options.paths)
    reader = Reader(options)
    cut = None
    if options.split:
        cut = split_time(reader, files, events, options.split)
        if cut is None:
            raise SystemExit(f"--split {options.split}: no line of that build and not a time")
    groups: dict = defaultdict(Group)
    hunts: dict = {}
    waits: dict = {}
    for slot, life, line, span, trip, _following in reader.walk(files, events):
        build = reader.build_of(slot, line, events)
        name = group_name(options, slot, life, line, build, cut)
        _hunt(hunts, (slot, life), line, name, reader, build)
        _finale_wait(waits, (slot, life), line, name, reader, build)
        if reader.selected(line, build):
            groups[name].add((slot, life), line, span, trip)
    for name, floors, hours in (row for row in hunts.values() if isinstance(row, tuple)):
        if name in groups:
            groups[name].hunts.append((floors, hours))
    for name, hours in (row for row in waits.values() if isinstance(row, tuple)):
        if name in groups:
            groups[name].waits.append(hours)
    info = {"files": len(files), "slots_with_events": sorted(events), "split_time": cut}
    return dict(sorted(groups.items())), info


def _hunt(hunts: dict, key, line: dict, name: str, reader: Reader, build: str) -> None:
    """From the life's first Angband 80F+ arrival to its first arrival at permanent +25."""
    if line.get("dg") != 1:
        return
    row = hunts.get(key)
    if row is None:
        if line.get("d", 0) >= 80 and reader.in_window(line, build) \
                and (line.get("sp") or 0) < SPEED_GATE:
            hunts[key] = {"name": name, "w": line["w"], "floors": 0}
        elif line.get("d", 0) >= 80:
            hunts[key] = False   # began at +25 or outside the window: not a hunt of this run
        return
    if not isinstance(row, dict):
        return
    row["floors"] += 1
    if (line.get("sp") or 0) >= SPEED_GATE:
        hunts[key] = (row["name"], row["floors"], round((line["w"] - row["w"]) / 3600, 1))



def _finale_wait(waits: dict, key, line: dict, name: str, reader: Reader, build: str) -> None:
    """From the life's first Angband 95F+ arrival to its first Angband 99F+ arrival (the finale's
    preparation at 95F: coordinator 2026-12-16, finale-int-gate-1216); a life whose first 95F+
    arrival is outside the window is no wait of this run.  Read with ``--min-depth 95
    --max-depth 100`` (a group holds the waits of its selected lines only, as the hunts)."""
    if line.get("dg") != 1 or line.get("d", 0) < 95:
        return
    row = waits.get(key)
    if row is None:
        if reader.in_window(line, build) and line.get("d", 0) < 99:
            waits[key] = {"name": name, "w": line["w"]}
        else:
            waits[key] = False
        return
    if isinstance(row, dict) and line.get("d", 0) >= 99:
        waits[key] = (row["name"], round((line["w"] - row["w"]) / 3600, 1))

def group_name(options, slot, life, line, build, cut) -> str:
    if cut is not None:
        return "1 before" if line["w"] < cut else "2 after"
    by = options.by
    if by == "build":
        return build
    if by == "day":
        return time.strftime("%Y-%m-%d", time.localtime(line["w"]))
    if by == "life":
        return f"{slot}/{life}"
    if by == "slot":
        return slot
    return "all"


# -- output --------------------------------------------------------------------------------------
def _format(value) -> str:
    if value is None:
        return "n/a"
    number, _se, _n, small = value
    text = f"{number:.3g}" if abs(number) < 1000 else f"{number:.0f}"
    return text + ("?" if small else "")


def _percent(label: str, value):
    if value is None or not label.endswith("%"):
        return value
    number, se, n, small = value
    return 100 * number, None if se is None else 100 * se, n, small


def difference(before, after) -> tuple:
    """(after - before, mark): ``?`` too small, ``*`` over twice the standard error."""
    if before is None or after is None:
        return None, ""
    delta = after[0] - before[0]
    if before[3] or after[3]:
        return delta, "?"
    if before[1] is None or after[1] is None:
        return delta, ""
    error = math.sqrt(before[1] ** 2 + after[1] ** 2)
    return delta, "*" if error > 0 and abs(delta) > 2 * error else ""


def report(groups: dict, options) -> dict:
    out = {}
    for name, group in groups.items():
        values = {label: _percent(label, value) for label, value in metrics(group).items()}
        out[name] = {"sample": {"floors": group.floors, "lives": len(group.lives),
                                "hours": round(group.seconds / 3600, 1)},
                     "metrics": {label: None if value is None else
                                 {"value": round(value[0], 4),
                                  "se": None if value[1] is None else round(value[1], 4),
                                  "n": value[2], "small": bool(value[3])}
                                 for label, value in values.items()},
                     "tables": {table: dict(counter.most_common(TOP))
                                for table, counter in sorted(group.tables.items())},
                     "_values": values}
    return out


def render(result: dict, split: bool) -> str:
    names = list(result)
    labels = list(next(iter(result.values()))["_values"]) if result else []
    width = max([len(label) for label in labels] + [10])
    columns = [name[:16] for name in names] + (["diff", ""] if split and len(names) == 2 else [])
    rows = ["metric".ljust(width) + "".join(column.rjust(17) for column in columns)]
    for tag in ("floors", "lives", "hours"):
        rows.append(f"(sample) {tag}".ljust(width)
                    + "".join(str(result[name]["sample"][tag]).rjust(17) for name in names))
    for label in labels:
        values = [result[name]["_values"][label] for name in names]
        row = label.ljust(width) + "".join(_format(value).rjust(17) for value in values)
        if split and len(names) == 2:
            delta, mark = difference(*values)
            row += ("n/a" if delta is None else f"{delta:+.3g}").rjust(17) + " " + mark
        rows.append(row)
    for name in names:
        rows.append(f"\n[{name}]")
        for table, counter in result[name]["tables"].items():
            total = sum(counter.values()) or 1
            rows.append(f"  {table}: " + ", ".join(f"{key} {100 * count / total:.0f}%"
                                                   for key, count in counter.items()))
    return "\n".join(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--dungeon", default="1")
    parser.add_argument("--min-depth", type=int, default=80)
    parser.add_argument("--max-depth", type=int, default=90)
    parser.add_argument("--below-gate", action="store_true")
    parser.add_argument("--since")
    parser.add_argument("--until")
    parser.add_argument("--build")
    parser.add_argument("--by", choices=("all", "build", "day", "life", "slot"), default="all")
    parser.add_argument("--split")
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args(argv)
    groups, info = collect(options)
    result = report(groups, options)
    if options.json:
        json.dump({"info": info, "groups": {name: {key: value for key, value in row.items()
                                                   if key != "_values"}
                                            for name, row in result.items()}},
                  sys.stdout, ensure_ascii=False, indent=1)
        print()
    else:
        print(render(result, bool(options.split)))
        print("\n" + json.dumps(info, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
