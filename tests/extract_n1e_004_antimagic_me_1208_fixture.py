"""Freeze the n1-e life-004 Anti-magic cave refusals (tests/test_n1e_004_antimagic_me_1208_recorded.py).

Source: the Magic-Eater n1-e life-004 (CL 33, bot-cf1e6a8e6), the Anti-magic cave 43F (floor
(16, 43, 0)), stopped by the owner with ``loop-detected`` at 2026-12-08 02:53:04 (turn 3162905).
Copied read-only from the server to C:/hengband/bot-client/jsonlog/incidents-n1e-004-025304:

  CAPTURE/state.jsonl.gz              the player-turn boards before the stop (3162659-3162905)
  CAPTURE/bot-decisions.jsonl.gz      the last 180 decision rows (3162333-3162905)
  CAPTURE/policy-state.json.gz        the policy summary of 02:53:00: the remembered terrain, the
                                      visit counts, the absorbed staffs, the power floor memory
  CAPTURE/exploration-ledger.json.gz  the floor's ledger

The fixture keeps every player-turn board (a refused command passes no turn), one compact row per decision (turn,
reason, key, position, messages), the summary's terrain, visit counts and absorbed staffs, the
over-extension record of the last decision, and the ledger.  Only this extraction tool reads the
copies; the committed test reads the fixture.

    python tests/extract_n1e_004_antimagic_me_1208_fixture.py
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

CAPTURE = Path("C:/hengband/bot-client/jsonlog/incidents-n1e-004-025304")
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-004-antimagic-me-1208.json.gz"
TERRAIN = ("known_t", "marked_t", "floor_t", "wall_t", "door_t", "rubble_t", "downstairs",
           "upstairs")


def main():
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        # Every board: a refused ``UCg`` leaves the turn as it was, so a turn has several.
        boards = [raw for raw in map(json.loads, stream) if raw.get("type") == "player_turn"]
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = list(map(json.loads, stream))
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"],
                  "reason": row["reason"], "key": row["key"], "position": row.get("position"),
                  "messages": row.get("messages") or []} for row in rows]
    with gzip.open(CAPTURE / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        summary = json.load(stream)
    with gzip.open(CAPTURE / "exploration-ledger.json.gz", "rt", encoding="utf-8") as stream:
        ledger = json.load(stream)
    state = summary["state"]
    fixture = {
        "source": f"{CAPTURE.name} (copied from the server)",
        "summary_created_at": summary["created_at"],
        "boards": boards,
        "decisions": decisions,
        "over_extension": rows[-1]["over_extension"],
        "terrain": {name: summary["terrain"][name] for name in TERRAIN},
        "visit_counts": [[*row["key"], row["count"]] for row in state["_visit_counts"]],
        "me_staff_absorbed": state["_me_staff_sequence"]["absorbed"],
        "ledger": ledger,
    }
    with gzip.GzipFile(OUTPUT, "wb", mtime=0) as out:
        out.write(json.dumps(fixture, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    print(OUTPUT.name, OUTPUT.stat().st_size, len(fixture["boards"]), len(decisions))


if __name__ == "__main__":
    main()
