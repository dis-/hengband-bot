"""Freeze n1-a life-550's Angband 57F visit of 2026-12-17 00:29:30-00:31:07: the wander in a pocket
of its own *Destruction* circles and the Recall at full HP.

Source: C:/hengband-backups/stuck-recall-1217/stuck-n1-a-life-550.tgz (state.jsonl and
jsonlog/bot-decisions.jsonl of the live slot, about 00:20-00:35), unpacked to a scratch directory.

The fixture keeps the visit's player-turn boards (the clock, health bars and progress dropped) and
the recorded decision's reason by turn (the first decision of each turn).

    python tests/extract_stuck_recall_open_floor_1217_fixture.py <state.jsonl> <bot-decisions.jsonl>
"""

from __future__ import annotations

import json
import lzma
import sys
from pathlib import Path

OUTPUT = Path(__file__).with_name("fixtures") / "stuck-recall-open-floor-1217"
DUNGEON, LEVEL = 1, 57
# The visit: the arrival by the up stairs (arrivals.jsonl ``t``) to the Recall's countdown.
FIRST_TURN, LAST_TURN = 6953405, 6955770
DROPPED = ("clock", "health_bar", "progress", "riding_health_bar")
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path):
    with open(path, encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    state, decisions = Path(sys.argv[1]), Path(sys.argv[2])
    boards = []
    for raw in _rows(state):
        floor = raw.get("floor") or {}
        if (raw.get("type") != "player_turn"
                or (floor.get("dungeon_id"), floor.get("level")) != (DUNGEON, LEVEL)
                or not FIRST_TURN <= raw.get("turn", 0) <= LAST_TURN):
            continue
        for name in DROPPED:
            raw.pop(name, None)
        boards.append(raw)
    reasons = {}
    for row in _rows(decisions):
        if FIRST_TURN <= row.get("turn", 0) <= LAST_TURN:
            reasons.setdefault(str(row["turn"]), row.get("reason"))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1a-550-stuck-recall-open-floor-1217", "boards": boards, "reasons": reasons},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, turns {boards[0]['turn']}-{boards[-1]['turn']}\n")


if __name__ == "__main__":
    main()
