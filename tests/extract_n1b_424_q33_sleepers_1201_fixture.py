"""Freeze n1-b life-424's Quest 33 stop: the sweep stopped by name with three Dagons asleep out of its walk.

Source: n1-b life-424 (Klackon Magic-Eater Lv46) on hengband.net, build bot-36b651837: Quest 33 taken at
2026-12-01 19:56:21, entered at 19:56:27 (turn 16650556) and stopped by name at 19:57:24 (turn
16656713, [14,35], ``quest:blocked:sweep-nothing-comes``; incident capture
20261201-195724-quest-blocked-sweep-nothing-comes).  Copied to C:/hengband-backups/pdca/captures/
q33-sweep-1201:

 * ``incident-captures/20261201-195724-quest-blocked-sweep-nothing-comes/town-arrival/policy.pkl``: the
   same process's town-arrival checkpoint (19:55:34, turn 16611842);
 * ``records/quest-plan.pkl``, ``records/sweep-kills.json``, ``records/map-memory.pkl``: the plan state,
   the tracked races' kills and the remembered maps the process left at the stop (quest_plan_record,
   quest_sweep_record, map_memory_record), which a restart restores;
 * ``incident-captures/.../snapshots/snapshots-current.jsonl.gz``: the process's boards; the fixture
   keeps the stop board (turn 16656713) and the board of the last powered detection (turn 16656692);
 * ``jsonlog/bot-decisions.jsonl``: the decisions of the whole quest visit (19:56:27-19:57:24).

    python tests/extract_n1b_424_q33_sleepers_1201_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/hengband-backups/pdca/captures/q33-sweep-1201")
CAPTURE = ROOT / "incident-captures" / "20261201-195724-quest-blocked-sweep-nothing-comes"
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-424-q33-sleepers-1201"
QUEST = 33
STOP_TURN = 16656713
DETECTION_TURN = 16656692
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(lines):
    for line in lines:
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def main():
    boards = {}
    with gzip.open(CAPTURE / "snapshots" / "snapshots-current.jsonl.gz", "rt", encoding="utf-8",
                   errors="surrogateescape") as stream:
        for raw in _rows(stream):
            if (raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST
                    and raw["turn"] in (STOP_TURN, DETECTION_TURN)):
                boards[raw["turn"]] = raw   # the last board of the turn: the one decided last
    with open(ROOT / "jsonlog" / "bot-decisions.jsonl", "rb") as stream:
        recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                     "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                     "hp": row["player"]["hp"]}
                    for row in _rows(stream) if "decision_sequence" in row
                    and row["floor"]["quest_id"] == QUEST]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, source in (("policy.pkl.xz", CAPTURE / "town-arrival" / "policy.pkl"),
                         ("quest-plan.pkl.xz", ROOT / "records" / "quest-plan.pkl"),
                         ("map-memory.pkl.xz", ROOT / "records" / "map-memory.pkl")):
        (OUTPUT / name).write_bytes(lzma.compress(source.read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1b-424-q33-sleepers-1201", "stop_board": boards[STOP_TURN],
         "detection_board": boards[DETECTION_TURN], "recorded": recorded,
         "sweep_kills": json.loads((ROOT / "records" / "sweep-kills.json").read_text(encoding="utf-8"))},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(recorded)} decisions\n")


if __name__ == "__main__":
    main()
