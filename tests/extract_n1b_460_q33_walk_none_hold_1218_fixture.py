"""Freeze n1-b life-460's Quest 33 stop: the general plan's wait on the entry stair [13,39].

Source: n1-b life-460 (Golem Magic-Eater Lv46, HP 926/926, build bot-9ebae1cd3) on the viewing server,
stopped by the watcher with ``stall:quest:blocked:hold`` on the quest floor [0,45,33] at
2026-12-18 10:26:58.  The capture was copied to
C:/hengband-backups/state-logs/n1b-460-q33-blocked-hold-20261218/ and unpacked under ``x/``:

 * ``state.jsonl.gz``: the last 62 player-turn boards (from turn 5396399, 10:26:40), all on [13,39]
   with no hostile in view or detected;
 * ``bot-posted-characters.jsonl.gz``: every posted key with its decision's reason since 10:15:38.

Kept: the first three boards, and the run of reasons the posted keys show (reason, key, count and the
time of the first), from which the test reads the record's own order.

Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1b_460_q33_walk_none_hold_1218_fixture.py [captures-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

CAPTURES = Path("C:/hengband-backups/state-logs/n1b-460-q33-blocked-hold-20261218/x")
STOP = "20261218-102658-stall-quest-blocked-hold"
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-460-q33-walk-none-hold-1218"
QUEST = 33
BOARDS = 3
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _runs(path: Path) -> list[dict]:
    runs: list[dict] = []
    for row in _rows(path):
        if row.get("character_index"):
            continue
        decision = row.get("decision") or {}
        reason, key = decision.get("reason"), decision.get("key")
        if runs and runs[-1]["reason"] == reason and runs[-1]["key"] == key:
            runs[-1]["count"] += 1
            continue
        runs.append({"time": row["time"][11:19], "reason": reason, "key": key, "count": 1})
    return runs


def main():
    root = (Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURES) / STOP
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST][:BOARDS]
    case = {"source": STOP, "boards": boards, "runs": _runs(root / "bot-posted-characters.jsonl.gz")}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "stop.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(boards)} boards, {len(case['runs'])} runs, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
