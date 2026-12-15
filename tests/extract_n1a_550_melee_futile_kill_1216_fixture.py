"""Freeze the n1-a life-550 boards of the melee_effect kill-line defect (2026-12-16).

Source (read-only): the server's ``~/hengbot-soak/n1-a/life-550/jsonlog/snapshots/`` files
``snapshots-20261216-072208-7f2178.jsonl.gz`` (turns 4686680-4744861) and
``snapshots-current.jsonl.gz`` (from 4744866, as of 2026-12-16 07:36), filtered on the server by
the board's ``"turn"`` into one gzip of JSON lines.  This keeps the ``player_turn`` boards of
``RANGES``: the eight one-blow イウォーク kills (4720769-4720804) and the six flee scenes with the
boards before each (the replay's policy decides each of them in order).

    python tests/extract_n1a_550_melee_futile_kill_1216_fixture.py <filtered.jsonl.gz>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

KILLS = (4720740, 4720811)
SCENES = (4742453, 4746663, 4757692, 4757852, 4760677, 4770061)
SPAN = 60  # game turns before a scene: about 15 boards
RANGES = (KILLS, *((scene - SPAN, scene) for scene in SCENES))
TARGET = Path(__file__).parent / "fixtures" / "n1a-550-melee-futile-kill-1216" / "boards.jsonl.xz"


def extract(source: Path) -> None:
    kept = []
    with gzip.open(source, "rt", encoding="utf-8") as lines:
        for line in lines:
            board = json.loads(line)
            if board.get("type") == "player_turn" and any(
                    low <= board["turn"] <= high for low, high in RANGES):
                kept.append(json.dumps(board, ensure_ascii=False, sort_keys=True))
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_bytes(lzma.compress(("\n".join(kept) + "\n").encode("utf-8")))
    print(len(kept), "boards ->", TARGET)


if __name__ == "__main__":
    extract(Path(sys.argv[1]))
