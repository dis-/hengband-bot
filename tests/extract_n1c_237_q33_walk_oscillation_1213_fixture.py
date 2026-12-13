"""Freeze n1-c life-237's Quest 33 stop: the mixed assault's walk and the lure's walk undid each other.

Source: n1-c life-237 (Zombie Magic-Eater Lv46, HP 890/890) on the viewing server, build bot-f633996d5,
halted by the server 2026-12-13 06:57:23 at turn 4855834 on [1,44] with
``stall:floor-dwell:quest-strategy:mixed-assault-walk``.  The capture was copied to
C:/hengband/bot-client/jsonlog/incidents-n1c-237-q33-walk-1213/
20261213-065723-stall-floor-dwell-quest-strategy-mixed-assault-walk:

 * ``state.jsonl.gz``: the 90 player-turn boards of the quest floor before the stop (4855577-4855834);
 * ``bot-decisions.jsonl.gz``: the last 193 decisions (4855258-4855831), kept as
   [sequence, turn, reason, key, y, x, hp].

No restart record (quest-plan.pkl, sweep-kills.json, map-memory.pkl) was captured; the test declares
the navigator it rebuilds.  Only this tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1c_237_q33_walk_oscillation_1213_fixture.py [capture-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

CAPTURE = Path("C:/hengband/bot-client/jsonlog/incidents-n1c-237-q33-walk-1213/"
               "20261213-065723-stall-floor-dwell-quest-strategy-mixed-assault-walk")
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-237-q33-walk-oscillation-1213"
QUEST = 33
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURE
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST]
    recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                 "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                 "hp": row["player"]["hp"]}
                for row in _rows(root / "bot-decisions.jsonl.gz")
                if "decision_sequence" in row and row["floor"]["quest_id"] == QUEST]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": root.name, "boards": boards, "recorded": recorded},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {len(recorded)} decisions, "
                     f"{(OUTPUT / 'boards.json.xz').stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
