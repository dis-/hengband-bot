"""Freeze n1-e life-028's last rests: a sensed Great Wyrm of Space-Time comes from 15 cells to 3.

Source: n1-e life-028 (Zombie Magic-Eater CL40, max HP 626) died on Angband 79F at 2026-12-26 07:45
(turn 3300672 the last board).  Copied from the server to
C:/hengband-backups/pdca/n1e-028-79f-wyrm-death-1226/:

 * ``state.jsonl.gz``: the boards of the last floor;
 * ``bot-decisions.jsonl.gz``: the decisions (reason and key kept, by turn);
 * ``policy-state.json.gz`` (the capture 20261226-074509-exit-no-marker): the absorbed-device lists
   and the powers used on the floor, as the policy held them at the death.

Only this tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1e_028_rest_sensed_summoner_1226_fixture.py [copies-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

COPIES = Path("C:/hengband-backups/pdca/n1e-028-79f-wyrm-death-1226")
OUTPUT = Path(__file__).with_name("fixtures") / "n1e-028-rest-sensed-summoner-1226"
# An ESP hunt of a sensed non-summoner; the rest with no awake hostile shown; the eleven rests beside
# the wyrm.
BOARDS = (3300374, 3300575, 3300608, 3300616, 3300621, 3300626, 3300630, 3300633, 3300638, 3300642,
          3300645, 3300650, 3300652)
# The detection before the rest of 3300575, on its cell: decided after the capture's state was written.
DETECTED = 3300571
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            yield json.loads(line)


def main():
    copies = Path(sys.argv[1]) if len(sys.argv) > 1 else COPIES
    boards = {}
    for raw in _rows(copies / "state.jsonl.gz"):
        if raw.get("type") == "player_turn" and raw["turn"] in BOARDS:
            boards.setdefault(raw["turn"], raw)
    decisions = [{"turn": row["turn"], "reason": row["reason"], "key": row["key"]}
                 for row in _rows(copies / "bot-decisions.jsonl.gz") if row.get("turn") in (*BOARDS, DETECTED)]
    with gzip.open(copies / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    case = {"source": copies.name, "boards": [boards[turn] for turn in BOARDS], "decisions": decisions,
            "me_device_lists": state["_me_device_lists"], "me_power_floor": state["_me_power_floor"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "case.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(case['boards'])} boards, {len(decisions)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
