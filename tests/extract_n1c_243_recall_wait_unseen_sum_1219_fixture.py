"""Extract the n1-c life-243 boards of 2026-12-19 07:14:40-47 (Angband 49F, the death) for
tests/test_n1c_243_recall_wait_unseen_sum_1219_recorded.py.

    python tests/extract_n1c_243_recall_wait_unseen_sum_1219_fixture.py \
        <directory with life-243/captures/20261219-071445-exit-no-marker unpacked from
         C:/hengband-backups/state-logs/n1c-243-49f-death-20261219/n1c243-death.tgz>

Writes tests/fixtures/n1c-243-recall-wait-unseen-sum-1219/boards.json.xz: the capture's boards
from game turn ``FIRST_TURN`` on (state.jsonl, as the game sent them), the live decisions of the
same turns (bot-decisions.jsonl: turn, sequence, reason, key), and from the capture's
policy-state.json (07:14:38, before the death) the absorbed-power lists (``_me_device_lists``)
and the staff absorption record (``_me_staff_sequence.absorbed``)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

FIRST_TURN = 2702002
CAPTURE = Path("life-243/captures/20261219-071445-exit-no-marker")
OUT = Path(__file__).with_name("fixtures") / "n1c-243-recall-wait-unseen-sum-1219" / "boards.json.xz"


def main(root: Path) -> None:
    capture = root / CAPTURE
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
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as handle:
        state = json.load(handle)["state"]
    lists = state["_me_device_lists"]
    absorbed = state["_me_staff_sequence"]["absorbed"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(
        {"boards": boards, "decisions": decisions, "me_device_lists": lists, "absorbed": absorbed},
        ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", [b["turn"] for b in boards])
    print(len(decisions), "decisions", [(d["turn"], d["reason"], d["key"]) for d in decisions])
    print(sorted(lists), absorbed)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
