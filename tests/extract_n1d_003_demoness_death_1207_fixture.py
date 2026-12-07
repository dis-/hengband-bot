"""Freeze n1-d life-003's death on Orc cave 19F: the absorbed Teleport Away cast beside the confuser.

Source: n1-d life-003 (Zombie Magic-Eater CL16, max HP 214, build bot-8ef62e978; hengband.net
2026-12-07 17:16, killed by <スラーネッシュ>の女悪魔), the incident capture copied to
C:/hengband/bot-client/jsonlog/incidents-n1d-003-171625/incident-captures/20261207-171620-player-death:

 * ``snapshots/snapshots-current.jsonl.gz``: the ring's tail (read member by member), which holds every
   board of the 19F visit (667451, the arrival by Recall, to 668237, the death);
 * ``decision-tail.jsonl``: the decisions of those boards;
 * ``town-arrival/policy.pkl``: the town-arrival checkpoint, whose absorbed-device lists
   (``_me_device_lists``: the staff, wand and rod screens the policy last read) the replay needs.

Kept (tests/fixtures/n1d-003-demoness-death-1207.jsonl.gz): one ``me_device_lists`` row, one
``recorded`` row per decided turn of the floor (turn, reason, key, HP, confused) and the
player_turn boards 667451-667825 (the arrival to the first board beside the awake demoness; the
last board of each turn, the one decided).  A board row lists in ``_same`` the fields equal to the
previous board's and leaves them out (tests/support/finale_416.boards' scheme).

    python tests/extract_n1d_003_demoness_death_1207_fixture.py [capture-dir]
"""

from __future__ import annotations

import gzip
import json
import sys
import zlib
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "C:/hengband/bot-client/jsonlog/incidents-n1d-003-171625/incident-captures/"
    "20261207-171620-player-death")
OUTPUT = Path(__file__).with_name("fixtures") / "n1d-003-demoness-death-1207.jsonl.gz"
FLOOR = [3, 19, 0]
FIRST_TURN, LAST_BOARD_TURN = 667451, 667825


def _members(data: bytes) -> bytes:
    """The gzip members of a ring tail that starts mid-member."""
    data = data[data.find(b"\x1f\x8b\x08"):]
    out = b""
    while data:
        stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            out += stream.decompress(data)
        except zlib.error:
            following = data.find(b"\x1f\x8b\x08", 1)
            if following < 0:
                break
            data = data[following:]
            continue
        data = stream.unused_data
    return out


def _device_lists() -> dict:
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy

    policy = restore_checkpoint_bytes(HengbotPolicy, (ROOT / "town-arrival" / "policy.pkl").read_bytes())
    return {kind: [dict(row) for row in rows] for kind, (_turn, rows) in policy._me_device_lists.items()}


def main():
    boards = {}
    for line in _members((ROOT / "snapshots" / "snapshots-current.jsonl.gz").read_bytes()).split(b"\n"):
        try:
            raw = json.loads(line.decode("utf-8", "surrogateescape"))
        except ValueError:
            continue
        if raw.get("type") == "player_turn" and FIRST_TURN <= raw["turn"] <= LAST_BOARD_TURN:
            boards[raw["turn"]] = raw   # the last board of the turn: the one decided
    recorded = {}
    for line in (ROOT / "decision-tail.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("turn", 0) >= FIRST_TURN and [row["floor"].get(key) for key in
                                                ("dungeon_id", "level", "quest_id")] == FLOOR:
            recorded.setdefault(row["turn"], {
                "type": "recorded", "turn": row["turn"], "reason": row["reason"], "key": row["key"],
                "hp": row["player"]["hp"], "confused": "confused" in row["player"]["status"]})
    lists = _device_lists()
    previous = None
    with gzip.GzipFile(OUTPUT, "wb", mtime=0) as out:
        out.write((json.dumps({"type": "me_device_lists", "lists": lists}, ensure_ascii=False,
                              sort_keys=True) + "\n").encode("utf-8"))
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
