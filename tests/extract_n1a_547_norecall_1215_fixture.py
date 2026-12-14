"""Build tests/fixtures/n1a-547-norecall-1215/ (n1-a life-547, Amberite Chaos Warrior Lv29, town,
2026-12-15 00:37: town:blocked:no-safe-recall-destination after the Orc cave's 23F return).

Source: the supervisor's stop capture 20261215-003751-town-blocked-no-safe-recall-destination:
the last player_turn board of state.jsonl.gz (turn 2792288, the stop's board) and the stop
decision's row of bot-decisions.jsonl.gz (its reason, fundraising mode and over-extension).

Usage: python tests/extract_n1a_547_norecall_1215_fixture.py <capture dir>
"""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fixtures" / "n1a-547-norecall-1215"
STOP_TURN = 2792288


def main(capture: str) -> None:
    capture_dir = Path(capture)
    board = None
    with gzip.open(capture_dir / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("type") == "player_turn" and row.get("turn") == STOP_TURN:
                board = row
    with gzip.open(capture_dir / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    stop = rows[-1]
    assert board is not None and stop["turn"] == STOP_TURN, (stop["turn"], board is None)
    decision = {key: stop.get(key) for key in (
        "turn", "reason", "fundraising", "over_extension", "depth_safety", "terminal_admission")}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "board.json.xz").write_bytes(lzma.compress(
        json.dumps(board, ensure_ascii=False, separators=(",", ":")).encode("utf-8")))
    (OUT / "stop-decision.json").write_text(
        json.dumps(decision, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(OUT, decision["reason"])


if __name__ == "__main__":
    main(sys.argv[1])
