"""Freeze n1-d life-001's Angband 30F stop: the absorbed detections cast again and again at 95% failure.

Source: n1-d life-001 (Zombie Magic-Eater Lv31, HP 503) on hengband.net, build bot-5cb8dbfd4: recalled
from the town at 2026-12-05 09:17 (turn 2141060), landed on Angband 30F at (26,15) (turn 2141371) and
stopped by the loop guard at (26,11) (turn 2142158, ``loop-detected``; incident capture
20261205-091715-loop-detected).  Copied to C:/hengband-backups/pdca/captures/n1d-001-detect-recast-1205:

 * ``town-arrival/policy.pkl``: the same process's town-arrival checkpoint (09:16:51, turn 2139543);
 * ``snapshots-current.jsonl.gz``: the process's live snapshot generation (jsonlog/snapshots); the
   fixture keeps the last two town boards (2141048, 2141060: the Recall read and awaited) and every board
   of the 30F floor to the stop;
 * ``decision-tail.jsonl``: the last 300 decisions (jsonlog/bot-decisions.jsonl); the fixture keeps
   [sequence, turn, reason, key, y, x, messages] from the Recall read on.

    python tests/extract_n1d_001_detect_recast_1205_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/hengband-backups/pdca/captures/n1d-001-detect-recast-1205")
OUTPUT = Path(__file__).with_name("fixtures") / "n1d-001-detect-recast-1205"
FIRST_TURN = 2141048
STOP_TURN = 2142158
FLOOR_LEVEL = 30
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(stream):
    try:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    except EOFError:   # the live generation's last member was being written at the copy
        return


def main():
    boards = []
    with gzip.open(ROOT / "snapshots-current.jsonl.gz", "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for raw in _rows(stream):
            floor = raw.get("floor") or {}
            if (raw.get("type") == "player_turn" and FIRST_TURN <= raw["turn"] <= STOP_TURN
                    and (floor.get("in_town") or floor.get("level") == FLOOR_LEVEL)):
                boards.append(raw)
    recorded = []
    for line in (ROOT / "decision-tail.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["turn"] >= FIRST_TURN:
            position = row.get("position") or {}
            recorded.append({"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                             "key": row["key"], "position": [position.get("y"), position.get("x")],
                             "messages": [str(message) for message in row.get("messages") or []]})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "policy.pkl.xz").write_bytes(
        lzma.compress((ROOT / "town-arrival" / "policy.pkl").read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1d-001-detect-recast-1205", "boards": boards, "recorded": recorded},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {len(recorded)} decisions\n")


if __name__ == "__main__":
    main()
