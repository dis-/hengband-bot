"""Extract tests/fixtures/n1a-550-town-pile-memory-1216/.

Source: n1-a life-550's stop of 2026-12-16 20:36:49 (loop-detected in town 0 on the inn leg
town:cross-town-bm-tour:travel-1, '9' at (23,91) and '1' at (22,92)), the incident capture
20261216-203649-loop-detected: its bot-decisions.jsonl.gz and state.jsonl.gz.  decisions.json.xz
holds every decision row's turn, position, reason and key; boards.jsonl.xz the board of each
decided turn as the bot read it (the first state line of that turn).

    python tests/extract_n1a_550_town_pile_memory_1216_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-pile-memory-1216"


if __name__ == "__main__":
    capture = Path(sys.argv[1])
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    decisions = [[row["turn"], [row["position"]["y"], row["position"]["x"]], row["reason"], row["key"]]
                 for row in rows]
    turns = {turn for turn, _position, _reason, _key in decisions}
    boards = {}
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                board = json.loads(line)
                if board.get("turn") in turns:
                    boards.setdefault(board["turn"], line.strip())
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "decisions.json.xz").write_bytes(
        lzma.compress(json.dumps(decisions, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    (FIXTURE / "boards.jsonl.xz").write_bytes(lzma.compress(
        "".join(boards[turn] + "\n" for turn in sorted(boards)).encode("utf-8"), preset=PRESET))
    print(len(decisions), len(boards), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))
