"""Freeze the n1-c life-227 unseen-area pocket loop (tests/test_n1c_227_stuck_wander_1130_recorded.py).

Source: the viewing Magic-Eater n1-c life-227 (Zombie, Lv 33), dungeon 12 29F (floor (12, 29, 0)),
stopped by the server with ``loop-detected`` at 2026-11-30 14:30:37 (turn 3273703).  Copied
read-only from the viewing server (~/hengbot-soak/n1-c/life-227/captures/) to
C:/hengband-backups/pdca/captures/n1c-227-stuck-wander-1130:

  CAPTURE/state.jsonl.gz          the 89 player-turn boards before the stop (turns 3273180-3273710)
  CAPTURE/bot-decisions.jsonl.gz  their decision rows
  CAPTURE/policy-state.json.gz    the policy summary of 14:30:17 (turn 3273163, decision 14499):
                                  the remembered terrain, the visit counts, the probed frontiers

The fixture keeps the boards from turn 3273503 (the walk down the Anaguma tunnel before the unseen
hit) to the end, their compact decision rows, and from the summary the remembered terrain (the
game remembers no unlit floor, so the room past the tunnel is only in the policy's memory), the
visit counts and the probed frontiers.  Only this extraction tool reads the copies; the committed
test reads the fixture.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path


ROOT = Path("C:/hengband-backups/pdca/captures/n1c-227-stuck-wander-1130")
CAPTURE = ROOT / "20261130-143037-loop-detected"
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-227-stuck-wander-1130.json.gz"
FIRST = 3273503
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [row for row in map(json.loads, stream)
                  if row.get("type") == "player_turn" and row["turn"] >= FIRST]
    decisions = []
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("turn", 0) >= FIRST:
                decisions.append({"turn": row["turn"], "reason": row["reason"], "key": row["key"],
                                  "position": row.get("position")})
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        summary = json.load(stream)
    state = summary["state"]
    fixture = {
        "source": f"{CAPTURE.name} (copied from the viewing server)",
        "summary_created_at": summary["created_at"],
        "boards": boards,
        "decisions": decisions,
        "terrain": {name: summary["terrain"][name] for name in TERRAIN},
        "visit_counts": [[*row["key"], row["count"]] for row in state["_visit_counts"]],
        "probed_frontiers": state["_probed_frontiers"],
    }
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(fixture, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, len(boards), len(decisions))


if __name__ == "__main__":
    main()
