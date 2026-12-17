"""Extract the n1-b life-459 boards of 2026-12-17 13:13:44-56 (Angband 89F -> 87F, the death) for
tests/test_n1b_459_stair_back_1217_recorded.py.

    python tests/extract_n1b_459_stair_back_1217_fixture.py \
        C:/hengband-backups/state-logs/n1b-459-death-20261217/20261217-131359-exit-no-marker

Writes tests/fixtures/n1b-459-stair-back-1217/boards.json.xz: the capture's player-turn boards
from game turn ``FIRST_TURN`` on (state.jsonl, as the game sent them), the live decisions of the same turns
(bot-decisions.jsonl: time, sequence, turn, reason, key) and the capture's absorption record
(policy-state.json ``_me_staff_sequence.absorbed``)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

FIRST_TURN = 6957181
OUT = Path(__file__).with_name("fixtures") / "n1b-459-stair-back-1217" / "boards.json.xz"


def main(capture: Path) -> None:
    boards = []
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            raw = json.loads(line)
            if raw.get("turn", 0) >= FIRST_TURN and raw.get("type") == "player_turn":
                boards.append(raw)
    decisions = []
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("turn", 0) >= FIRST_TURN:
                decisions.append({key: row.get(key) for key in
                                  ("time", "decision_sequence", "turn", "reason", "key")})
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as handle:
        absorbed = json.load(handle)["state"]["_me_staff_sequence"]["absorbed"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(
        {"boards": boards, "decisions": decisions, "absorbed": absorbed},
        ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", [b["turn"] for b in boards])
    print(len(decisions), "decisions", [(d["turn"], d["reason"], d["key"]) for d in decisions])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
