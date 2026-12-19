"""Build tests/fixtures/finale-crowd-n1b-460-1219.jsonl.gz (n1-b life-460's last Angband 99F
boards, 2026-12-19 05:04:28-05:05:18, the death in a crowd after the teleports).

Source: the stop capture of n1-b life-460
(C:/hengband-backups/state-logs/n1b-460-99f-finale-death-20261219/n1b460-death.tgz,
captures/20261219-050521-observed-without-operation): state.jsonl.gz (the 59 player_turn boards
the ring kept, turns 5774133-5774293), policy-state.json.gz (written 05:04:36: the Magic-Eater's device
lists ``_me_device_lists`` as the game last displayed them, rod 5774204, staff 5774210, wand
5774215, and the absorption record ``_me_staff_sequence.absorbed``) and bot-decisions.jsonl.gz
(the live turn, reason and key of the decisions on those boards).  The first row (type
``policy_state``) carries those values unchanged (``decisions``: [turn, reason, key]); each
board keeps only the fields that differ from the previous board and names the rest in ``_same``
(tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1b_460_finale_crowd_1219_fixture.py <state.jsonl.gz>
       <policy-state.json.gz> <bot-decisions.jsonl.gz>
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUT = "finale-crowd-n1b-460-1219.jsonl.gz"


def main(state: str, policy_state: str, decisions: str) -> None:
    with gzip.open(policy_state, "rt", encoding="utf-8") as stream:
        saved = json.load(stream)
    latches = saved["state"]  # flight_recorder policy_state, the required names
    header = {"type": "policy_state", "created_at": saved.get("created_at"),
              "_me_device_lists": latches["_me_device_lists"],
              "absorbed": latches["_me_staff_sequence"]["absorbed"]}
    with gzip.open(decisions, "rt", encoding="utf-8") as stream:
        decided = [json.loads(line) for line in stream if line.strip()]
    rows = []
    with gzip.open(state, "rt", encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            floor = row.get("floor") or {}
            if (row.get("type") != "player_turn" or floor.get("dungeon_id") != 1
                    or floor.get("level") != 99):
                continue
            rows.append(row)
    turns = {row["turn"] for row in rows}
    header["decisions"] = [[row["turn"], row["reason"], row["key"]] for row in decided
                           if row.get("turn") in turns]
    previous = None
    with gzip.open(FIXTURES / OUT, "wt", encoding="utf-8") as stream:
        stream.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for row in rows:
            written = row
            if previous is not None:
                same = [key for key in row if key in previous and previous[key] == row[key]
                        and key not in ("type", "turn")]
                written = {key: value for key, value in row.items() if key not in same}
                if same:
                    written["_same"] = same
            stream.write(json.dumps(written, ensure_ascii=False, separators=(",", ":")) + "\n")
            previous = row
    print(len(rows), rows[0]["turn"], rows[-1]["turn"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
