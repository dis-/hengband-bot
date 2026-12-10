"""Freeze n1-e life-009's Quest 33 stop: the detection walk and the sweep walk alternated at [15,39].

Source: n1-e life-009 (Zombie Magic-Eater Lv46) on hengband.net, build bot-c383c5f72: Quest 33 entered
after the town-arrival checkpoint of 2026-12-11 03:19:30 (turn 8556432) and stopped by the loop detector at
03:22:15 (turn 8564536, [15,39], ``loop-detected``; captures 20261211-032212-loop-detected and
20261211-032210-livelock-exhausted).  Copied to C:/hengband-backups/pdca/captures/n1e-009-q33-walk-loop-1211
(SOURCE.txt):

 * ``town-arrival/policy.pkl``: the same process's town-arrival checkpoint;
 * ``records/quest-plan.pkl``, ``records/sweep-kills.json``, ``records/map-memory.pkl``: the plan state,
   the tracked races' kills and the remembered maps the process left at the stop (quest_plan_record,
   quest_sweep_record, map_memory_record), which a restart restores;
 * ``snapshots-current.jsonl.gz``: the process's live snapshot generation; the fixture keeps the quest
   floor's boards from FIRST_TURN (the last Detect Evil on [15,39] before the teleport) to the stop, and
   the two boards whose messages tell of the unnamed deaths (UNNAMED_TURNS);
 * ``bot-decisions.jsonl.gz``: the capture's last decisions ([sequence, turn, reason, key, y, x, hp]).

    python tests/extract_n1e_009_q33_walk_loop_1211_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/hengband-backups/pdca/captures/n1e-009-q33-walk-loop-1211")
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-009-q33-walk-loop-1211"
QUEST = 33
FIRST_TURN = 8563989
STOP_TURN = 8564536
UNNAMED_TURNS = (8559353, 8559358)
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
    boards, unnamed = [], []
    with gzip.open(ROOT / "snapshots-current.jsonl.gz", "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for raw in _rows(stream):
            if raw.get("type") != "player_turn" or raw["floor"].get("quest_id") != QUEST:
                continue
            if FIRST_TURN <= raw["turn"] <= STOP_TURN:
                boards.append(raw)
            elif raw["turn"] in UNNAMED_TURNS:
                unnamed.append({"turn": raw["turn"], "messages": raw["messages"]})
    with gzip.open(ROOT / "bot-decisions.jsonl.gz", "rt", encoding="utf-8", errors="surrogateescape") as stream:
        recorded = [{"sequence": row["decision_sequence"], "turn": row["turn"], "reason": row["reason"],
                     "key": row["key"], "position": [row["position"]["y"], row["position"]["x"]],
                     "hp": row["player"]["hp"]}
                    for row in _rows(stream) if "decision_sequence" in row and row["floor"]["quest_id"] == QUEST]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, source in (("policy.pkl.xz", ROOT / "town-arrival" / "policy.pkl"),
                         ("quest-plan.pkl.xz", ROOT / "records" / "quest-plan.pkl"),
                         ("map-memory.pkl.xz", ROOT / "records" / "map-memory.pkl")):
        (OUTPUT / name).write_bytes(lzma.compress(source.read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1e-009-q33-walk-loop-1211", "boards": boards, "unnamed": unnamed, "recorded": recorded,
         "sweep_kills": json.loads((ROOT / "records" / "sweep-kills.json").read_text(encoding="utf-8"))},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {len(unnamed)} unnamed, {len(recorded)} decisions\n")


if __name__ == "__main__":
    main()
