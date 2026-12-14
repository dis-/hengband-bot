"""Build tests/fixtures/n1a-547-town-1214/ (n1-a life-547, Amberite Chaos Warrior Lv2, town,
2026-12-14 19:48: the Alchemist entrance loop beside a sleeping 戦傷兵士).

Source: the supervisor's stop capture 20261214-194849-no-key-exhausted (state.jsonl.gz, the
player_turn boards outside the store, and bot-decisions.jsonl.gz, the live decisions) of
turns 244195-244251: the step off the Alchemist's entrance after the purchase to the
``town:entrance-wait-refused:livelock:exhausted`` board.

Usage: python tests/extract_n1a_547_town_1214_fixture.py <capture dir>
"""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fixtures" / "n1a-547-town-1214"
FIRST, LAST = 244195, 244251


def main(capture: str) -> None:
    capture_dir = Path(capture)
    boards = []
    with gzip.open(capture_dir / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("type") == "player_turn" and FIRST <= row.get("turn", 0) <= LAST:
                boards.append(row)
    live = []
    with gzip.open(capture_dir / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if FIRST <= (row.get("turn") or 0) <= LAST:
                live.append([row["turn"], row.get("reason"), row.get("key")])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(boards, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
    (OUT / "live-decisions.json.xz").write_bytes(lzma.compress(
        json.dumps(live, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
    print(len(boards), [row["turn"] for row in boards], live)


if __name__ == "__main__":
    main(sys.argv[1])
