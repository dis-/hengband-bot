"""Freeze the n1-b life-424 Orc cave 23F explore dwell (tests/test_n1b_424_explore_dwell_1130_recorded.py).

Source: the viewing Magic-Eater n1-b life-424 (Klackon, Lv 35), Orc cave 23F (floor (3, 23, 0), the
dungeon's last floor), stopped by the server with ``stall:floor-dwell:explore`` at 2026-11-30
21:02:53 (turn 5678404).  Copied read-only from the viewing server (~/hengbot-soak/n1-b/life-424/) to
C:/hengband-backups/pdca/captures/n1b-424-explore-dwell-1130:

  CAPTURE/state.jsonl.gz              the 32 player-turn boards before the stop (5678280-5678404)
  CAPTURE/bot-decisions.jsonl.gz      their decision rows
  CAPTURE/policy-state.json.gz        the policy summary of 21:02:20: the remembered terrain, the
                                      visit counts, the probed frontiers
  CAPTURE/exploration-ledger.json.gz  the floor's ledger (write-offs, mapped areas, searches)
  decisions-compact.jsonl.gz          one compact row per decision of jsonlog/bot-decisions.jsonl.1
                                      and .jsonl (19:49-21:02): time, turn, reason, position and the
                                      map_memory counts (known cells, open frontiers, write-offs)

The fixture keeps the 32 boards, their compact decision rows, the summary's terrain, visit counts
and probed frontiers, the ledger, and the known-cell count of each explore decision of this floor
visit (20:26:56-21:02:53, from decisions-compact).  Only this extraction tool reads the copies; the
committed test reads the fixture.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path


ROOT = Path("C:/hengband-backups/pdca/captures/n1b-424-explore-dwell-1130")
CAPTURE = ROOT / "20261130-210253-stall-floor-dwell-explore"
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-424-explore-dwell-1130.json.gz"
VISIT_START = "2026-11-30T20:26:56+0900"   # the recall's landing on this floor visit
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [row for row in map(json.loads, stream) if row.get("type") == "player_turn"]
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        decisions = [{"turn": row["turn"], "reason": row["reason"], "key": row["key"],
                      "position": row.get("position"),
                      "map_memory": {"open_frontiers": row["map_memory"]["open_frontiers"],
                                     "down_stairs": row["map_memory"]["down_stairs"]}}
                     for row in map(json.loads, stream)]
    with gzip.open(ROOT / "decisions-compact.jsonl.gz", "rt", encoding="utf-8") as stream:
        visit = [row for row in map(json.loads, stream)
                 if row["t"] >= VISIT_START and (row["floor"] or {}).get("level") == 23]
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
        "explore_known": [[row["turn"], row["known"]] for row in visit if row["reason"] == "explore"],
        "visit_rows": len(visit),
        "terrain": {name: summary["terrain"][name] for name in TERRAIN},
        "visit_counts": [[*row["key"], row["count"]] for row in state["_visit_counts"]],
        "probed_frontiers": state["_probed_frontiers"],
        "ledger": ledger,
    }
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(fixture, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, len(boards), len(decisions), len(fixture["explore_known"]))


if __name__ == "__main__":
    main()
