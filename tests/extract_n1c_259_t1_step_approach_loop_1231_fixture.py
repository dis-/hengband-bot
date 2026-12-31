"""Extract the n1-c life-259 boards of 2026-12-31 17:38 (Angband 46F, ``loop-detected``) for
tests/test_n1c_259_t1_step_approach_loop_1231_recorded.py.

Reads the capture where it was written (nothing but the standard library, so it runs on the
server from stdin) and writes the fixture to stdout:

    ssh <server> 'python3 - <life-259/incident-captures/20261231-173831-loop-detected>' \
        < tests/extract_n1c_259_t1_step_approach_loop_1231_fixture.py \
        > tests/fixtures/n1c-259-t1-step-approach-loop-1231/boards.json.xz

``snapshots``: every record of snapshots-current.jsonl.gz on the halt's 46F, from the floor's
arrival, as the game sent them; ``decisions``: decision-tail.jsonl's rows of the same turns (turn,
sequence, reason, key); and from policy-state.json (the halt's) the absorbed-power lists
(``_me_device_lists``), the staff absorption record (``_me_staff_sequence.absorbed``) and the
absorbed powers' landed uses on the floor (``_me_power_floor``)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

LEVEL = 46


def main(capture: Path, out) -> None:
    snapshots = []
    with gzip.open(capture / "snapshots" / "snapshots-current.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if (row.get("floor") or {}).get("level") == LEVEL or (snapshots and "floor" not in row):
                snapshots.append(row)
    first = snapshots[0]["turn"]
    decisions = []
    with open(capture / "decision-tail.jsonl", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                row = json.loads(line)
            except ValueError:
                continue  # the tail starts inside a row
            if row.get("turn", 0) >= first:
                decisions.append({key: row.get(key) for key in ("decision_sequence", "turn", "reason", "key")})
    state = json.loads((capture / "policy-state.json").read_text(encoding="utf-8"))["state"]
    payload = {"snapshots": snapshots, "decisions": decisions,
               "me_device_lists": state["_me_device_lists"],
               "absorbed": state["_me_staff_sequence"]["absorbed"],
               "me_power_floor": state["_me_power_floor"]}
    out.write(lzma.compress(json.dumps(payload, ensure_ascii=False).encode("utf-8")))
    print(len(snapshots), "snapshots", first, snapshots[-1]["turn"], len(decisions), "decisions", file=sys.stderr)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.stdout.buffer)
