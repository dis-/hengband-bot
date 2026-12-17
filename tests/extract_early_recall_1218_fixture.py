"""Freeze n1-b life-460's Angband 80-90F floor visits of 2026-12-18 03:11-03:35 that ended in
``stuck:deep-recall``: the early Recall the owner saw (2026-12-18 「n1-bの動きをしばらく見ていたが、帰還が
あまりにも早くないか？」).

Source: C:/hengband-backups/state-logs/early-recall-20261218 (copied from the server by the
coordinator): ``early.tgz`` (``early/rows-n1b.jsonl.gz``, the decision rows) and
``n1b-boards.tar`` (``snapshots-*.jsonl.gz``, the board stream), both unpacked into one directory.

For each ``stuck:deep-recall`` row whose floor visit the board stream holds whole (from the
first decision row on that floor to the Recall's), the fixture keeps the visit's player-turn
boards (the clock, health bars and progress dropped) and the live reason, key and verdict of
each decided turn: ``fixtures/early-recall-1218/<recall turn>.json.xz``.

    python tests/extract_early_recall_1218_fixture.py <unpacked-dir>
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
OUTPUT = Path(__file__).with_name("fixtures") / "early-recall-1218"
RECALL = "stuck:deep-recall"
DROPPED = ("clock", "health_bar", "progress", "riding_health_bar")
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        try:
            for line in stream:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue
        except EOFError:
            return


def _visits(rows):
    """[(first turn, recall turn, floor, {turn: (reason, key, verdict)})] of the Recall rows."""
    found = []
    start = 0
    for index, row in enumerate(rows):
        if index and (row.get("floor") != rows[index - 1].get("floor")
                      or row["turn"] < rows[index - 1]["turn"]):
            start = index
        if row.get("reason") != RECALL:
            continue
        floor = row["floor"]
        decided = {}
        for earlier in rows[start:index + 1]:
            verdict = (earlier.get("threat_tiers") or {}).get("deep_t1")
            decided[str(earlier["turn"])] = (earlier.get("reason"), earlier.get("key"), verdict)
        found.append((rows[start]["turn"], row["turn"], (floor["dungeon_id"], floor["level"]), decided))
    return found


def main():
    rows = [row for row in _rows(ROOT / "early" / "rows-n1b.jsonl.gz") if row.get("turn") is not None]
    visits = _visits(rows)
    boards = {}
    for path in sorted((ROOT / "boards").glob("snapshots-*.jsonl.gz")):
        for raw in _rows(path):
            if raw.get("type") == "player_turn" and raw.get("turn") is not None:
                boards[raw["turn"]] = raw
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for first, last, floor, decided in visits:
        kept = []
        for turn in sorted(boards):
            raw = boards[turn]
            here = raw.get("floor") or {}
            if first <= turn <= last and (here.get("dungeon_id"), here.get("level")) == floor:
                kept.append(raw)
        if not kept or kept[0]["turn"] > first or kept[-1]["turn"] != last:
            continue
        for raw in kept:
            for name in DROPPED:
                raw.pop(name, None)
        kept_turns = {str(raw["turn"]) for raw in kept}
        (OUTPUT / f"{last}.json.xz").write_bytes(lzma.compress(json.dumps(
            {"source": "n1b-460-early-recall-1218", "floor": list(floor),
             "decided": {turn: value for turn, value in decided.items() if turn in kept_turns},
             "boards": kept},
            ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
        sys.stdout.write(f"{last} {floor} {len(kept)} boards\n")


if __name__ == "__main__":
    main()
