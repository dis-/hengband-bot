"""Freeze n1-c life-235's second Quest 33 stop: the sweep walked its rounds with the quest open until the dwell stop.

Source: n1-c life-235 (Zombie Magic-Eater Lv47) on hengband.net, build bot-cbe1f5512: Quest 33 entered
after the town-arrival checkpoint of 2026-12-11 08:35:14 (turn 4540215), the process resumed at 11:10:42
and stopped at 11:45:46 (turn 4643269, [24,32], ``stall:floor-dwell:quest-strategy:sweep-walk``; capture
captures/20261211-114543-stall-floor-dwell-quest-strategy-sweep-walk).  Copied to
C:/hengband-backups/pdca/captures/n1c-235-q33-sweep-dwell-1211 (SOURCE.txt):

 * ``town-arrival/policy.pkl``: the process's town-arrival checkpoint;
 * ``records/quest-plan.pkl``, ``records/sweep-kills.json``, ``records/map-memory.pkl``: the plan state,
   the tracked races' kills and the remembered maps the process left at the stop, which a restart restores;
 * ``snapshots-current.jsonl.gz``: the process's live snapshot generation; the fixture keeps the quest
   floor's boards from FIRST_TURN (the last rounds of the sweep) to the stop;
 * ``bot-decisions.jsonl.gz``: the capture's last decisions ([sequence, turn, reason, key, y, x, hp]).

    python tests/extract_n1c_235_q33_sweep_dwell_1211_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = (Path(sys.argv[1]) if len(sys.argv) > 1
        else Path("C:/hengband-backups/pdca/captures/n1c-235-q33-sweep-dwell-1211"))
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-235-q33-sweep-dwell-1211"
QUEST = 33
FIRST_TURN = 4640000
STOP_TURN = 4643276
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
            if raw.get("type") != "player_turn" or raw["floor"].get("quest_id") != QUEST:
                continue
            if FIRST_TURN <= raw["turn"] <= STOP_TURN:
                boards.append(raw)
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
        {"source": "n1c-235-q33-sweep-dwell-1211", "boards": boards, "recorded": recorded,
         "sweep_kills": json.loads((ROOT / "records" / "sweep-kills.json").read_text(encoding="utf-8"))},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {len(recorded)} decisions\n")


if __name__ == "__main__":
    main()
