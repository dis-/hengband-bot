"""Extract the n1-b life-463 boards of 2026-12-20 05:29 (Angband 49F, the death) for
tests/test_n1b_463_remembered_t1_wait_1220_recorded.py.

    python tests/extract_n1b_463_remembered_t1_wait_1220_fixture.py \
        <directory holding life-463/captures/20261220-052956-exit-no-marker, a copy of
         C:/hengband-backups/pdca/deaths-49f-1220/n1b463>

Writes tests/fixtures/n1b-463-remembered-t1-wait-1220/boards.json.xz: every board of the capture
(state.jsonl's board snapshots, as the game sent them; all on the death's 49F), the live decisions of the same turns
(bot-decisions.jsonl: turn, sequence, reason, key), and from the capture's policy-state.json the
absorbed-power lists (``_me_device_lists``), the staff absorption record
(``_me_staff_sequence.absorbed``) and the absorbed powers' landed uses on the floor
(``_me_power_floor``).  The checkpoint was written at 05:29:47 (its floor memory at turn 3148323),
before the boards the test asks."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

from hengbot.model import BOARD_SNAPSHOT_TYPES

CAPTURE = Path("life-463/captures/20261220-052956-exit-no-marker")
OUT = Path(__file__).with_name("fixtures") / "n1b-463-remembered-t1-wait-1220" / "boards.json.xz"


def main(root: Path) -> None:
    capture = root / CAPTURE
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as handle:
        # The board snapshots only (a power list read is a snapshot of another type, model
        # BOARD_SNAPSHOT_TYPES; the replay posts no key for it).
        boards = [row for row in map(json.loads, handle) if row.get("type") in BOARD_SNAPSHOT_TYPES]
    first = boards[0]["turn"]
    decisions = []
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("turn", 0) >= first:
                decisions.append({key: row.get(key) for key in
                                  ("time", "decision_sequence", "turn", "reason", "key")})
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as handle:
        state = json.load(handle)["state"]
    lists = state["_me_device_lists"]
    absorbed = state["_me_staff_sequence"]["absorbed"]
    floor_memory = state["_me_power_floor"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(
        {"boards": boards, "decisions": decisions, "me_device_lists": lists, "absorbed": absorbed,
         "me_power_floor": floor_memory},
        ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", boards[0]["turn"], boards[-1]["turn"])
    print(len(decisions), "decisions", [(d["turn"], d["reason"], d["key"]) for d in decisions[-40:]])
    print(sorted(lists), absorbed)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
