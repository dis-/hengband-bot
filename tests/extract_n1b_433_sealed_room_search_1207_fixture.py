"""Freeze n1-b life-433's Yeek cave 2F loop: the up-stairs walk wandered a sealed room until loop-detected.

Source: n1-b life-433 (Klackon Magic-Eater Lv2, build bot-3daf181b7) on hengband.net, 2026-12-07 12:41-12:43:
after a fall to the Yeek cave's 2F the town return (``_returning_to_town``, return:explore, scavenge
fundraising) stood in a 7x5 room whose only open door led to a one-cell corridor stub [16,31]; every wall
had its SEARCH_LIMIT rounds, and ``fundraise:seek-upstairs-wander`` circled until loop-detected (capture
20261207-124356-loop-detected).  Copied to
jsonlog/incidents-n1b-432-433-1207/life-433/captures/20261207-124356-loop-detected:

 * ``state.jsonl.gz``: the boards of the captured window (25199-27703);
 * ``exploration-ledger.json.gz``: the floor's exploration ledger (search counts, written-off frontiers);
 * ``policy-state.json.gz``: the return's modes (``modes_and_latches``);
 * ``bot-decisions.jsonl.gz``: the decisions of those boards.

    python tests/extract_n1b_433_sealed_room_search_1207_fixture.py [capture-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "C:/hengband/bot-client/jsonlog/incidents-n1b-432-433-1207/life-433/captures/20261207-124356-loop-detected")
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-433-sealed-room-search-1207"
MODES = ("_fundraising_mode", "_returning_to_town", "_last_return_trigger",
         "_crossarea_fundraising_enforced", "_fundraising_runs_started")
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(name: str) -> list[dict]:
    with gzip.open(ROOT / name, "rt", encoding="utf-8", errors="surrogateescape") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main():
    modes = json.loads(gzip.decompress((ROOT / "policy-state.json.gz").read_bytes()))["modes_and_latches"]
    recorded = {}
    for row in _lines("bot-decisions.jsonl.gz"):
        recorded.setdefault(row["turn"], {"turn": row["turn"], "reason": row["reason"], "key": row["key"]})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "case.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1b-433-sealed-room-search-1207", "boards": _lines("state.jsonl.gz"),
         "ledger": json.loads(gzip.decompress((ROOT / "exploration-ledger.json.gz").read_bytes())),
         "modes": {name: modes[name] for name in MODES},
         "recorded": [recorded[turn] for turn in sorted(recorded)]},
        ensure_ascii=False).encode("utf-8", "surrogateescape"), preset=PRESET))


if __name__ == "__main__":
    main()
