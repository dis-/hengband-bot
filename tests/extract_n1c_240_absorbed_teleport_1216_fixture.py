"""Extract the n1-c life-240 boards of 2026-12-16 21:17:12-15 (Angband 48F, the death) for
tests/test_n1c_240_absorbed_teleport_1216_recorded.py.

    python tests/extract_n1c_240_absorbed_teleport_1216_fixture.py \
        C:/hengband-backups/captures-n1c-240-1216/20261216-211720-exit-no-marker

Writes tests/fixtures/n1c-240-absorbed-teleport-1216/boards.json.xz: the capture's boards from
game turn ``FIRST_TURN`` on (state.jsonl, as the game sent them) and the live decisions of the
same turns (bot-decisions.jsonl: turn, sequence, reason, key)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

FIRST_TURN = 1865840
OUT = Path(__file__).with_name("fixtures") / "n1c-240-absorbed-teleport-1216" / "boards.json.xz"


def main(capture: Path) -> None:
    boards = []
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            raw = json.loads(line)
            if raw.get("turn", 0) >= FIRST_TURN:
                boards.append(raw)
    decisions = []
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("turn", 0) >= FIRST_TURN:
                decisions.append({key: row.get(key) for key in
                                  ("time", "decision_sequence", "turn", "reason", "key")})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps({"boards": boards, "decisions": decisions},
                                             ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", [b["turn"] for b in boards])
    print(len(decisions), "decisions", [(d["turn"], d["reason"], d["key"]) for d in decisions])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
