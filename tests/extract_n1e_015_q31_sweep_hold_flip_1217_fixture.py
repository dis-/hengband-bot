"""Freeze n1-e life-015's Quest 31 stops: the placement sweep and the retake of the hold took turns.

Source: n1-e life-015 (Zombie Magic-Eater Lv25, build bot-92234b835) on the viewing server, stopped by
the driver with ``loop-detected`` (``navigation exhausted``) on the quest floor [0,22,31] at
2026-12-17 12:19:31 (turn 1276648) and 12:19:48 (turn 1278063).  The captures were copied to
C:/hengband-backups/state-logs/n1e-015-town-loop-20261217/:

 * ``state.jsonl.gz``: the player-turn boards of the quest floor before each stop;
 * ``bot-decisions.jsonl.gz``: the decisions on them (the second capture's log ends where the first
   one's does, at turn 1276637), kept as sequence, turn, reason, key, cell and HP.

The third stop (12:20:16) was not copied.  Only this tool reads the copies; the committed test reads
the fixture.

    python tests/extract_n1e_015_q31_sweep_hold_flip_1217_fixture.py [captures-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

CAPTURES = Path("C:/hengband-backups/state-logs/n1e-015-town-loop-20261217")
STOPS = ("20261217-121931-loop-detected", "20261217-121948-loop-detected")
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-015-q31-sweep-hold-flip-1217"
QUEST = 31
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
                if "decision_sequence" in row and "player" in row and row["floor"]["quest_id"] == QUEST]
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
