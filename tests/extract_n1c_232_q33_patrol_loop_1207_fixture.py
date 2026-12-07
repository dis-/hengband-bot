"""Freeze the n1-c life-232 Quest 33 patrol loop of 2026-12-07
(tests/test_n1c_232_q33_patrol_loop_1207_recorded.py).

Source: the viewing Magic-Eater n1-c life-232 (Zombie, CL 46, HP 924/924) on Quest 33 『クローン地獄』
(floor (0, 45, 33)), stopped with ``loop-detected`` ("navigation exhausted at floor=(0, 45, 33)
turn=4428102") at 2026-12-07 23:42:14.  Copied read-only from the viewing server to
C:/hengband/bot-client/jsonlog/incidents-n1c-232-234214:

  CAPTURE/state.jsonl.gz          the 72 player-turn boards before the stop (4427764-4428102)
  CAPTURE/bot-decisions.jsonl.gz  the last 126 decision rows
  CAPTURE/policy-state.json.gz    the policy summary of 23:42:11: the remembered terrain and the
                                  engagement claims (``_engagement_avoid_cells``)
  jsonlog/last-decisions.jsonl    the compact last 300 decisions (t, p, hp, r, k), from 4426722

The fixture keeps the boards of the two alternations at [7,59]/[8,60] (and the walk into them),
one compact row per decision, the compact rows, the summary's terrain and engagement claims.  Only
this extraction tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1c_232_q33_patrol_loop_1207_fixture.py
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1c-232-234214")
CAPTURE = ROOT / "captures" / "20261207-234214-loop-detected"
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-232-q33-patrol-loop-1207.json.gz"
WINDOWS = ((4427780, 4427809), (4428073, 4428102))
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")


def _kept(turn):
    return any(first <= turn <= last for first, last in WINDOWS)


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [row for row in map(json.loads, stream)
                  if row.get("type") == "player_turn" and _kept(int(row["turn"]))]
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"],
                      "reason": row["reason"], "key": row["key"], "position": row.get("position"),
                      "visible_hostiles": row.get("visible_hostiles")}
                     for row in map(json.loads, stream)]
    with (ROOT / "jsonlog" / "last-decisions.jsonl").open(encoding="utf-8") as stream:
        compact = [{"turn": row["t"], "position": row["p"], "hp": row["hp"], "reason": row["r"],
                    "key": row["k"]} for row in map(json.loads, stream)]
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        summary = json.load(stream)
    fixture = {
        "source": f"{CAPTURE.name} (copied from the viewing server)",
        "summary_created_at": summary["created_at"],
        "boards": boards,
        "decisions": decisions,
        "compact": compact,
        "terrain": {name: summary["terrain"][name] for name in TERRAIN},
        "engagement_avoid_cells": summary["state"]["_engagement_avoid_cells"],
    }
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(fixture, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, OUTPUT.stat().st_size, len(boards), len(decisions), len(compact))


if __name__ == "__main__":
    main()
