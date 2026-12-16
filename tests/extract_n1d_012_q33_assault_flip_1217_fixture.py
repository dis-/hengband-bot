"""Freeze n1-d life-012's two Quest 33 stops: the mixed assault's walk stepped back and forth.

Source: n1-d life-012 (Zombie Magic-Eater Lv46, HP 889/890) on the viewing server, stopped by the
driver with ``loop-detected`` (``navigation exhausted``) on the quest floor [0,45,33] twice:
2026-12-17 01:47:04 (turn 7711996) and, four minutes after the restart, 01:51:01 (turn 7717251).
The captures were copied to C:/hengband-backups/captures-n1d-012-1217/:

 * ``state.jsonl.gz``: the player-turn boards of the quest floor before each stop;
 * ``bot-decisions.jsonl.gz``: the decisions on them, kept as [sequence, turn, reason, key, y, x, hp].

No restart record was captured; the test declares the navigator it rebuilds.  Only this tool reads the
copies; the committed test reads the fixture.

    python tests/extract_n1d_012_q33_assault_flip_1217_fixture.py [captures-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

CAPTURES = Path("C:/hengband-backups/captures-n1d-012-1217")
STOPS = ("20261217-014709-loop-detected", "20261217-015101-loop-detected")
OUTPUT = Path(__file__).with_name("fixtures") / "n1d-012-q33-assault-flip-1217"
QUEST = 33
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _case(root: Path) -> dict:
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST]
    recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                 "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                 "hp": row["player"]["hp"]}
                for row in _rows(root / "bot-decisions.jsonl.gz")
                if "decision_sequence" in row and row["floor"]["quest_id"] == QUEST]
    return {"source": root.name, "boards": boards, "recorded": recorded}


def main():
    captures = Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURES
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for number, stop in enumerate(STOPS, 1):
        case = _case(captures / stop)
        target = OUTPUT / f"stop{number}.json.xz"
        target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                         .encode("utf-8", "surrogateescape"), preset=PRESET))
        sys.stdout.write(f"{target} {len(case['boards'])} boards, {len(case['recorded'])} decisions, "
                         f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
