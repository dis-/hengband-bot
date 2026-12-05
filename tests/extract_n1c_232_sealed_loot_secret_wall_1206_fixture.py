"""Freeze the n1-c life-232 Orc cave 23F sealed-loot / secret-wall ping-pong
(tests/test_n1c_232_sealed_loot_secret_wall_1206_recorded.py).

Source: the viewing Magic-Eater n1-c life-232 (Zombie, Lv 31), Orc cave 23F (floor (3, 23, 0)),
build bot-5f1b037a1, stopped by the server with ``stall:floor-dwell:seek-secret-wall`` at
2026-12-06 07:59:07 (turn 1839084).  Copied read-only from the viewing server to
C:/hengband/bot-client/jsonlog/incidents-n1c-232-075907:

  CAPTURE/state.jsonl.gz              the 32 player-turn boards before the stop (1838767-1839084)
  CAPTURE/bot-decisions.jsonl.gz      the last 159 decision rows (21189-21347)
  CAPTURE/policy-state.json.gz        the policy summary of 07:58:36: the remembered terrain, the
                                      visit counts, the probed frontiers, the absorbed-power uses
                                      of the floor visit (``_me_power_floor``)
  CAPTURE/exploration-ledger.json.gz  the floor's ledger (searches, write-offs, mapped areas)

The fixture keeps the boards, one compact row per decision (turn, reason, key, position,
messages), the summary's terrain, visit counts, probed frontiers and absorbed-power uses, and the
ledger.  Only this extraction tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1c_232_sealed_loot_secret_wall_1206_fixture.py
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1c-232-075907")
CAPTURE = ROOT / "20261206-075907-stall-floor-dwell-seek-secret-wall"
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-232-sealed-loot-secret-wall-1206.json.gz"
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [row for row in map(json.loads, stream) if row.get("type") == "player_turn"]
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"],
                      "reason": row["reason"], "key": row["key"], "position": row.get("position"),
                      "messages": row.get("messages") or []}
                     for row in map(json.loads, stream)]
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        summary = json.load(stream)
    with gzip.open(CAPTURE / "exploration-ledger.json.gz", "rt", encoding="utf-8") as stream:
        ledger = json.load(stream)
    state = summary["state"]
    fixture = {
        "source": f"{CAPTURE.name} (copied from the viewing server)",
        "summary_created_at": summary["created_at"],
        "boards": boards,
        "decisions": decisions,
        "terrain": {name: summary["terrain"][name] for name in TERRAIN},
        "visit_counts": [[*row["key"], row["count"]] for row in state["_visit_counts"]],
        "probed_frontiers": state["_probed_frontiers"],
        "me_power_floor": state["_me_power_floor"],
        "ledger": ledger,
    }
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(fixture, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, OUTPUT.stat().st_size, len(boards), len(decisions))


if __name__ == "__main__":
    main()
