"""Extract tests/fixtures/n1e-loot-pile-loop-1214/.

Source: n1-e life-011's stop of 2026-12-14 02:39 (loop-detected on Angband 95F, cells (56,120)
(57,121) (57,122) (58,122)), the incident capture n1e-loot-loop-023905: its bot-decisions.jsonl.gz
and state.jsonl.gz.  From the last melee decisions before the loot (turn FIRST) to the stop:
decisions.json.xz holds every decision row's turn, reason and key (the stop row is the last), and
boards.jsonl.xz the board of each decided turn as the bot read it.

    python tests/extract_n1e_loot_pile_loop_1214_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

from support.town_arrival_fixture import PRESET

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-loot-pile-loop-1214"
FIRST = 7785420


if __name__ == "__main__":
    capture = Path(sys.argv[1])
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    decisions = [[row["turn"], row["reason"], row["key"]] for row in rows if row["turn"] >= FIRST]
    turns = {turn for turn, _reason, _key in decisions}
    boards = {}
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                board = json.loads(line)
                if board["turn"] in turns:
                    boards.setdefault(board["turn"], line.strip())
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "decisions.json.xz").write_bytes(
        lzma.compress(json.dumps(decisions, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    (FIXTURE / "boards.jsonl.xz").write_bytes(lzma.compress(
        "".join(boards[turn] + "\n" for turn in sorted(boards)).encode("utf-8"), preset=PRESET))
    print(len(decisions), len(boards), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))
