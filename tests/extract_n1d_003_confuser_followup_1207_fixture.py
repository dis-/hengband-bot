"""Freeze the n1-d life-003 boards of the confuser follow-up (the sleeper shot and the cure chain).

The same capture as tests/extract_n1d_003_demoness_death_1207_fixture.py (whose readers this reuses):
the 19F boards 667451 (the arrival) to 667981 (the board after the fight that scared the demoness
away), which hold the shot at the sleeping <スラーネッシュ>の女悪魔 (667820) and the chain of cures
undone by her claws (667833-667948), the floor's decisions and the absorbed-device lists of the
town-arrival checkpoint.  Same row scheme (``me_device_lists``, ``recorded``, boards with ``_same``).

    python tests/extract_n1d_003_confuser_followup_1207_fixture.py [capture-dir]
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import extract_n1d_003_demoness_death_1207_fixture as base

OUTPUT = Path(__file__).with_name("fixtures") / "n1d-003-confuser-followup-1207.jsonl.gz"
FIRST_TURN, LAST_BOARD_TURN = 667451, 667981


def main():
    boards = {}
    for line in base._members((base.ROOT / "snapshots" / "snapshots-current.jsonl.gz").read_bytes()).split(b"\n"):
        try:
            raw = json.loads(line.decode("utf-8", "surrogateescape"))
        except ValueError:
            continue
        if raw.get("type") == "player_turn" and FIRST_TURN <= raw["turn"] <= LAST_BOARD_TURN:
            boards[raw["turn"]] = raw   # the last board of the turn: the one decided
    recorded = {}
    for line in (base.ROOT / "decision-tail.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("turn", 0) >= FIRST_TURN and [row["floor"].get(key) for key in
                                                ("dungeon_id", "level", "quest_id")] == base.FLOOR:
            recorded.setdefault(row["turn"], {
                "type": "recorded", "turn": row["turn"], "reason": row["reason"], "key": row["key"],
                "hp": row["player"]["hp"], "confused": "confused" in row["player"]["status"]})
    previous = None
    with gzip.GzipFile(OUTPUT, "wb", mtime=0) as out:
        out.write((json.dumps({"type": "me_device_lists", "lists": base._device_lists()},
                              ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
        for turn in sorted(recorded):
            out.write((json.dumps(recorded[turn], ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
        for turn in sorted(boards):
            raw = boards[turn]
            row = dict(raw)
            if previous is not None:
                same = sorted(key for key in raw if key in previous and previous[key] == raw[key]
                              and key not in ("turn", "type"))
                for key in same:
                    del row[key]
                if same:
                    row["_same"] = same
            previous = raw
            out.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode(
                "utf-8", "surrogateescape"))
    print(OUTPUT, OUTPUT.stat().st_size, len(boards), len(recorded))


if __name__ == "__main__":
    main()
