"""Extract the n1-c life-248 boards of 2026-12-23 16:44 (Angband 44F, loop-detected) for
tests/test_n1c_248_anaguma_wall_passer_1223_recorded.py.

    python tests/extract_n1c_248_anaguma_wall_passer_1223_fixture.py \
        C:/hengband-backups/pdca/captures/n1c-248-anaguma-explore-loop-1223/20261223-164411-loop-detected

The source is a read-only copy of the viewing server's
~/hengbot-soak/n1-c/life-248/captures/20261223-164411-loop-detected (sha256 of the copied files:
bot-decisions.jsonl.gz 8c7f7ca258530c0ae670ba84e5d2fe11581a877e2a834cd3b5ce8e8d5a3d91f3,
state.jsonl.gz 2a8702e4650b458bc6f03900e7aebeb2397b883984a9d9a3dd101cd6bc064529,
policy-state.json.gz 3d33b5c017371719699a0cf13615dc614faf2ff851617d318db2ab4db8d1b87e).

Writes tests/fixtures/n1c-248-anaguma-wall-passer-1223/boards.json.xz: every board of the capture
(state.jsonl's board snapshots, all on 44F), the live decisions of the same turns
(bot-decisions.jsonl: turn, sequence, reason, key; the loop guard's own row left out), and from
the capture's policy-state.json the absorbed-power lists (``_me_device_lists``), the staff
absorption record (``_me_staff_sequence.absorbed``) and the absorbed powers' landed uses on the
floor (``_me_power_floor``)."""
from __future__ import annotations

import gzip
import json
import lzma
import sys
from pathlib import Path

from hengbot.model import BOARD_SNAPSHOT_TYPES

OUT = Path(__file__).with_name("fixtures") / "n1c-248-anaguma-wall-passer-1223" / "boards.json.xz"


def main(capture: Path) -> None:
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as handle:
        boards = [row for row in map(json.loads, handle) if row.get("type") in BOARD_SNAPSHOT_TYPES]
    first = boards[0]["turn"]
    decisions = []
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as handle:
        for row in map(json.loads, handle):
            if row.get("turn", 0) >= first and row.get("reason") != "loop-detected":
                decisions.append({key: row.get(key) for key in
                                  ("time", "decision_sequence", "turn", "reason", "key")})
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as handle:
        state = json.load(handle)["state"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(
        {"boards": boards, "decisions": decisions, "me_device_lists": state["_me_device_lists"],
         "absorbed": state["_me_staff_sequence"]["absorbed"], "me_power_floor": state["_me_power_floor"]},
        ensure_ascii=False).encode("utf-8")))
    print(len(boards), "boards", boards[0]["turn"], boards[-1]["turn"], len(decisions), "decisions")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
