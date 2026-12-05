"""Freeze n1-d life-001's town visit that departed with the INT drained (2026-12-05 09:16-09:17).

Source: n1-d life-001 (Zombie Magic-Eater Lv31, HP 503) on hengband.net, build bot-5cb8dbfd4, copied
to C:/hengband-backups/pdca/captures/n1d-001-detect-recast-1205 (the copy
tests/extract_n1d_001_detect_recast_1205_fixture.py froze the 30F floor from):

 * ``snapshots-current.jsonl.gz``: the process's live snapshot generation; this fixture keeps every
   town board from the town-arrival checkpoint (turn 2139543) to the Recall's wait (2141060);
 * ``decision-tail.jsonl``: the last 300 decisions; the fixture keeps [sequence, turn, reason, key]
   of the same turns.

The policy is the same town-arrival checkpoint (09:16:51, turn 2139543), already frozen as
tests/fixtures/n1d-001-detect-recast-1205/policy.pkl.xz; it is not copied again.

    python tests/extract_me_int_drain_restore_1205_fixture.py [source-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/hengband-backups/pdca/captures/n1d-001-detect-recast-1205")
OUTPUT = Path(__file__).with_name("fixtures") / "me-int-drain-restore-1205"
FIRST_TURN = 2139543
LAST_TURN = 2141060
PRESET = 9 | lzma.PRESET_EXTREME
# The boards the client decides on (cli: every type but protocol.NON_BOARD_SNAPSHOT_TYPES).
BOARD_TYPES = ("player_turn", "store")


def _rows(stream):
    try:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    except EOFError:   # the live generation's last member was being written at the copy
        return


def main():
    boards = []
    with gzip.open(ROOT / "snapshots-current.jsonl.gz", "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for raw in _rows(stream):
            if (raw.get("type") in BOARD_TYPES and FIRST_TURN <= raw["turn"] <= LAST_TURN
                    and (raw.get("floor") or {}).get("in_town")):
                boards.append(raw)
    recorded = []
    for line in (ROOT / "decision-tail.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if FIRST_TURN <= row["turn"] <= LAST_TURN:
            recorded.append({"sequence": row["decision_sequence"], "turn": row["turn"],
                             "reason": row["reason"], "key": row["key"]})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1d-001-detect-recast-1205", "boards": boards, "recorded": recorded},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards, {len(recorded)} decisions\n")


if __name__ == "__main__":
    main()
