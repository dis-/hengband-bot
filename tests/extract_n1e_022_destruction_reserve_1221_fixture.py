"""Extract tests/fixtures/n1e-022-destruction-reserve-1221.json.xz (tests/test_n1e_022_destruction_reserve_1221_recorded.py).

Source: the server's stop capture of n1-e life-022 (Magic-Eater Lv40, max HP 776, build
bot-084f09767), kept in C:/hengband-backups/state-logs/n1e-022-81f-no-destruction-20261221/
``n1e022b.tgz`` -- captures/20261221-021653-dungeon-blocked-deep-arrival-without-destruction.

Extract the archive into its own empty directory and pass the capture directory:

    python tests/extract_n1e_022_destruction_reserve_1221_fixture.py <capture>

Kept: the first ``KEPT`` player-turn boards of Angband 79F (before the Recall was read), their
live decisions, and the policy's staff list at the stop (``_me_device_lists`` ``staff``, read on
79F at turn 3051707: *破壊* 5 of 15).
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

TARGET = Path(__file__).with_name("fixtures") / "n1e-022-destruction-reserve-1221.json.xz"
PRESET = 9 | lzma.PRESET_EXTREME
KEPT = 8


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    capture = Path(sys.argv[1])
    boards = [row for row in _lines(capture / "state.jsonl.gz")
              if row.get("type") == "player_turn" and row["floor"]["level"] == 79
              and not row["player"].get("recalling")][:KEPT]
    turns = {row["turn"] for row in boards}
    decisions = [{"turn": row["turn"], "key": row["key"], "reason": row["reason"]}
                 for row in _lines(capture / "bot-decisions.jsonl.gz") if row["turn"] in turns]
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    value = {"source": capture.name, "boards": boards, "decisions": decisions,
             "staff_list": state["_me_device_lists"]["staff"]}
    TARGET.write_bytes(lzma.compress(json.dumps(value, ensure_ascii=False).encode("utf-8"),
                                     preset=PRESET))
    print(TARGET.name, len(boards), len(decisions), TARGET.stat().st_size)


if __name__ == "__main__":
    main()
