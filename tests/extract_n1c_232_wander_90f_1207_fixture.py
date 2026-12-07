"""Freeze the n1-c life-232 Angband 90F ``stuck:wander`` circle
(tests/test_n1c_232_wander_90f_1207_recorded.py).

Source: the viewing Magic-Eater n1-c life-232 (Zombie, CL 45, HP 1008/1008), Angband 90F (floor
(1, 90, 0)), stopped by the owner with ``stall:floor-dwell:stuck:wander`` at 2026-12-07 20:59:05
(turn 4234778).  Copied read-only from the viewing server to
C:/hengband/bot-client/jsonlog/incidents-n1c-232-205905:

  CAPTURE/state.jsonl.gz              the 88 player-turn boards before the stop (4234403-4234780)
  CAPTURE/bot-decisions.jsonl.gz      the last 174 decision rows
  CAPTURE/policy-state.json.gz        the policy summary of 20:59:00: the remembered terrain, the
                                      visit counts, the probed frontiers, the absorbed-power uses
  CAPTURE/exploration-ledger.json.gz  the floor's ledger (write-offs, mapped areas)

The fixture keeps the boards, one compact row per decision (turn, reason, key, position, rung,
messages), the summary's terrain, visit counts, probed frontiers and absorbed-power uses, and the
ledger.  Only this extraction tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1c_232_wander_90f_1207_fixture.py
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1c-232-205905/captures")
CAPTURE = ROOT / "20261207-205905-stall-floor-dwell-stuck-wander"
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-232-wander-90f-1207.json.gz"
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [row for row in map(json.loads, stream) if row.get("type") == "player_turn"]
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"],
                      "reason": row["reason"], "key": row["key"], "position": row.get("position"),
                      "rung": row.get("rung"), "messages": row.get("messages") or []}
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
