"""Freeze n1-c life-241's last Quest 33 boards: the Healing and the teleports spent, Recall unread.

Source: n1-c life-241 (Zombie Magic-Eater Lv46, max HP 982, permanent +14) died on the quest floor
[0,45,33] at 2026-12-17 14:54:30.  The driver's capture (``exit-no-marker``) and the life's decision
log from 14:45 were copied to C:/hengband-backups/state-logs/n1c-241-death-20261217/:

 * ``20261217-145435-exit-no-marker/state.jsonl.gz``: the last 59 player-turn boards (turns
   4660395-4660563, 14:53:16-14:54:30);
 * ``decisions-1445-death.jsonl.gz``: every decision from the entry (14:45:40), kept here as
   sequence, turn, reason, key, cell and HP for the quest floor.

Only this tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1c_241_q33_leave_when_spent_1217_fixture.py [copies-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

COPIES = Path("C:/hengband-backups/state-logs/n1c-241-death-20261217")
CAPTURE = "20261217-145435-exit-no-marker"
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-241-q33-leave-when-spent-1217"
QUEST = 33
# The boards kept: the quiet one before the last assault, and the 103-hostile landing.
BOARDS = (4660395, 4660480)
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    copies = Path(sys.argv[1]) if len(sys.argv) > 1 else COPIES
    boards = {}
    for raw in _rows(copies / CAPTURE / "state.jsonl.gz"):
        if (raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST
                and raw["turn"] in BOARDS and raw["turn"] not in boards):
            boards[raw["turn"]] = raw
    recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                 "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                 "hp": row["player"]["hp"]}
                for row in _rows(copies / "decisions-1445-death.jsonl.gz")
                if "decision_sequence" in row and "player" in row and row["floor"]["quest_id"] == QUEST]
    case = {"source": f"{copies.name}/{CAPTURE}", "boards": [boards[turn] for turn in BOARDS],
            "recorded": recorded}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "death.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(case['boards'])} boards, {len(recorded)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
