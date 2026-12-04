"""Freeze n1-c life-231's Quest 33 stop: the lure and the sweep walked the player back and forth.

Source: n1-c life-231 (Zombie Magic-Eater Lv46) on hengband.net, build bot-310fb1e20: Quest 33 taken at
2026-12-05 01:14:14, entered at 01:14:22 (turn 3969706) and stopped by the livelock guard at 01:32:35
(turn 4004110, [15,52], ``livelock:exhausted``; incident capture 20261205-013235-livelock-exhausted).
Copied to C:/hengband-backups/pdca/captures/q33-oscillation-1205:

 * ``town-arrival/policy.pkl``: the same process's town-arrival checkpoint (01:13:48, turn 3969023);
 * ``records/quest-plan.pkl``, ``records/sweep-kills.json``, ``records/map-memory.pkl``: the plan state,
   the tracked races' kills and the remembered maps the process left at the stop (quest_plan_record,
   quest_sweep_record, map_memory_record), which a restart restores;
 * ``snapshots-current.jsonl.gz``: the process's live snapshot generation (jsonlog/snapshots, from turn
   3986889); the fixture keeps the quest floor's boards from turn 4004030 (the player on [14,45], the
   lure walk's last steps) to the stop;
 * ``quest-decisions.jsonl``: the decisions of the quest visit (jsonlog/bot-decisions.jsonl.1 and
   bot-decisions.jsonl, rows of quest 33: [sequence, turn, reason, key, y, x, hp]).

    python tests/extract_n1c_231_q33_oscillation_1205_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/hengband-backups/pdca/captures/q33-oscillation-1205")
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-231-q33-oscillation-1205"
QUEST = 33
FIRST_TURN = 4004030
STOP_TURN = 4004110
# The decisions kept: the last LAST_DECISIONS of the visit (the 200-hold at [24,70], the cats, the lure
# walk and the stop).
LAST_DECISIONS = 400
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
            if (raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST
                    and FIRST_TURN <= raw["turn"] <= STOP_TURN):
                boards.append(raw)
    recorded = [json.loads(line) for line in (ROOT / "quest-decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, source in (("policy.pkl.xz", ROOT / "town-arrival" / "policy.pkl"),
                         ("quest-plan.pkl.xz", ROOT / "records" / "quest-plan.pkl"),
                         ("map-memory.pkl.xz", ROOT / "records" / "map-memory.pkl")):
        (OUTPUT / name).write_bytes(lzma.compress(source.read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1c-231-q33-oscillation-1205", "boards": boards,
         "recorded": [{"sequence": row[0], "turn": row[1], "reason": row[2], "key": row[3],
                       "position": [row[4], row[5]], "hp": row[6]} for row in recorded[-LAST_DECISIONS:]],
         "sweep_kills": json.loads((ROOT / "records" / "sweep-kills.json").read_text(encoding="utf-8"))},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {min(len(recorded), LAST_DECISIONS)} decisions\n")


if __name__ == "__main__":
    main()
