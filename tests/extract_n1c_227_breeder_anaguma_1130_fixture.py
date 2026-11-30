"""Freeze the n1-c life-227 breeder stream at an Anaguma pocket (tests/test_n1c_227_breeder_anaguma_1130_recorded.py).

Source: the viewing Magic-Eater n1-c life-227 (Zombie, Lv 33), dungeon 12 29F (floor (12, 29, 0)),
stopped by the server with ``stall:floor-dwell:melee:anaguma`` at 2026-11-30 12:55:08.  Copied
read-only from the viewing server (~/hengbot-soak/n1-c/life-227/captures/) to
C:/hengband-backups/pdca/captures/n1c-227-breeder-anaguma-1130:

  CAPTURE/state.jsonl.gz          the 126 player-turn boards before the stop (turns 3136423-3138388)
  CAPTURE/bot-decisions.jsonl.gz  their decision rows
  CAPTURE/policy-state.json.gz    the stop's policy summary (the Anaguma plan, the breeder latch
                                  and its engagement window)

The fixture keeps every board, the compact decision rows, the plan and the breeder state the
process held at the stop.  Only this extraction tool reads the copies; the committed test reads
the fixture.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path


ROOT = Path("C:/hengband-backups/pdca/captures/n1c-227-breeder-anaguma-1130")
CAPTURE = ROOT / "captures" / "20261130-125508-stall-floor-dwell-melee-anaguma"
OUTPUT = Path(__file__).with_name("fixtures") / "n1c-227-breeder-anaguma-1130.json.gz"
BREEDER_FIELDS = (
    "_breeder_breakthrough_floor",
    "_breeder_engagement_floor",
    "_breeder_engagement_start_count",
    "_breeder_engagement_start_turn",
    "_breeder_engagement_actions",
    "_breeder_engagement_race",
    "_breeder_engagement_killed",
)


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [row for row in map(json.loads, stream) if row.get("type") == "player_turn"]
    decisions = []
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("turn", 0) >= boards[0]["turn"]:
                decisions.append({"turn": row["turn"], "reason": row["reason"], "key": row["key"],
                                  "position": row.get("position")})
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    fixture = {
        "source": f"{CAPTURE.name} (copied from the viewing server)",
        "boards": boards,
        "decisions": decisions,
        "stop_plan": state["_anaguma_plan"],
        "breeder": {name: state[name] for name in BREEDER_FIELDS},
    }
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(fixture, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, len(boards), len(decisions))


if __name__ == "__main__":
    main()
