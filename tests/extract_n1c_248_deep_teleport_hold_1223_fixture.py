"""Extract the n1-c life-248 boards of 2026-12-23 18:21 (Angband 55F-56F, loop-detected) for
tests/test_n1c_248_deep_teleport_hold_1223_recorded.py.

    python tests/extract_n1c_248_deep_teleport_hold_1223_fixture.py \
        C:/hengband-backups/pdca/captures/n1c-248-anaguma-explore-loop-1223/20261223-182112-loop-detected

The source is a read-only copy of the viewing server's
~/hengbot-soak/n1-c/life-248/captures/20261223-182112-loop-detected (sha256 of the copied files:
bot-decisions.jsonl.gz 996c2e0da398776da0b1952085caeeec65d1b1ce5e8147e048fa800ffded9557,
state.jsonl.gz 9a3613af16e6c401203b0bd16815c2b98a4853b6d8885a4e65db7428ebfb779e,
policy-state.json.gz b94b2944b168bc103eee373bfeaefe7033f49e2b1f106978cec27fdcf0284cc3).

Writes tests/fixtures/n1c-248-deep-teleport-hold-1223/boards.json.xz: the capture's boards from
turn 3556503 (the last on 55F, where the staircase is taken) to its end, one row per board with
the live decision of the same turn (None where the bot had not answered), and from the capture's
policy-state.json the absorbed-power lists (``_me_device_lists``) and the staff absorption record
(``_me_staff_sequence.absorbed``)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from collections import defaultdict
from pathlib import Path

from hengbot.model import BOARD_SNAPSHOT_TYPES

OUT = Path(__file__).with_name("fixtures") / "n1c-248-deep-teleport-hold-1223" / "boards.json.xz"
FIRST_TURN = 3556503


def main(capture: Path) -> None:
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as handle:
        boards = [row for row in map(json.loads, handle)
                  if row.get("type") in BOARD_SNAPSHOT_TYPES and row["turn"] >= FIRST_TURN]
    live = defaultdict(list)
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as handle:
        for row in map(json.loads, handle):
            if row.get("turn", 0) >= FIRST_TURN and row.get("reason") != "loop-detected":
                live[row["turn"]].append({key: row.get(key) for key in
                                          ("time", "decision_sequence", "turn", "reason", "key")})
    decisions = [live[board["turn"]].pop(0) if live[board["turn"]] else None for board in boards]
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as handle:
        state = json.load(handle)["state"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(
        {"boards": boards, "decisions": decisions, "me_device_lists": state["_me_device_lists"],
         "absorbed": state["_me_staff_sequence"]["absorbed"]}, ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", boards[0]["turn"], boards[-1]["turn"],
          sum(row is not None for row in decisions), "decisions")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
