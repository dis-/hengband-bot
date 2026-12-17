"""Freeze n1-e life-017's Quest 32 stop: the hold, the sweep's two steps and the retake, five times.

Source: n1-e life-017 (Zombie Magic-Eater Lv36, HP 674, build bot-708463167) on the viewing server,
stopped by the driver with ``loop-detected`` on the quest floor [0,25,32] at 2026-12-17 16:26:47.
The capture was copied to C:/hengband-backups/state-logs/n1e-017-quest-loop-20261217/:

 * ``state.jsonl.gz``: the last 119 player-turn boards (turns 2662580-2663725, 16:26:39-16:26:44);
 * ``bot-decisions.jsonl.gz``: the decisions on them, kept as sequence, turn, reason, key, cell and HP.

Only this tool reads the copy; the committed test reads the fixture.

    python tests/extract_n1e_017_q32_hold_sweep_cycle_1217_fixture.py [captures-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

CAPTURES = Path("C:/hengband-backups/state-logs/n1e-017-quest-loop-20261217")
STOP = "20261217-162647-loop-detected"
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-017-q32-hold-sweep-cycle-1217"
QUEST = 32
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    root = (Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURES) / STOP
    boards = [raw for raw in _rows(root / "state.jsonl.gz")
              if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST]
    recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                 "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                 "hp": row["player"]["hp"]}
                for row in _rows(root / "bot-decisions.jsonl.gz")
                if "decision_sequence" in row and "player" in row and row["floor"]["quest_id"] == QUEST]
    case = {"source": STOP, "boards": boards, "recorded": recorded}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "stop.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(boards)} boards, {len(recorded)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
