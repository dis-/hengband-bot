"""Extract tests/fixtures/n1b-429-lava-wait-1205/ (tests/test_n1b_429_lava_wait_1205_recorded.py).

Source: n1-b life-429 (Klackon Magic-Eater Lv42, max HP 694, build bot-a853b568c), dead on
Angband 89F at 2026-12-05 22:09:54, turn 9714845, on the deep lava pool (12,12).  The automatic
incident capture C:/hengband/bot-client/jsonlog/incidents-n1b-429-death/ (read-only):

  snapshots/snapshots-current.jsonl.gz
                       the last generation of the snapshot log: a tail of a multi-member gzip
                       (one member per write), so it is read from its first whole member on
  decision-tail.jsonl  the decision log's tail (turn, reason, key)
  town-arrival/policy.pkl
                       the absorbed-power lists (``_me_device_lists``) of the last town arrival
                       (9710140-9710145; the snapshot log does not carry them): *Destruction*
                       18/22, Teleportation 36, no absorbed Healing

Kept: the player_turn boards from 9714602 (the fight before the lava, HP 633) to the death, the
first board of every game turn the bot decided on, the live decision of each and the lists.

    python tests/extract_n1b_429_lava_wait_1205_fixture.py
"""
import json
import lzma
import pathlib
import pickle
import sys
import zlib
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-429-death")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-429-lava-wait-1205"
FIRST, LAST = 9714602, 9714845


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _members(path):
    """The lines of every whole gzip member of a cut multi-member file."""
    data = path.read_bytes()
    position = data.find(b"\x1f\x8b\x08")
    while 0 <= position < len(data):
        stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            raw = stream.decompress(data[position:])
        except zlib.error:
            position = data.find(b"\x1f\x8b\x08", position + 1)
            continue
        yield from (line for line in raw.split(b"\n") if line.strip())
        if not stream.eof:
            return
        position = len(data) - len(stream.unused_data)


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    for line in _members(ROOT / "snapshots" / "snapshots-current.jsonl.gz"):
        row = json.loads(line)
        if (row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST
                and row["turn"] not in seen):
            seen.add(row["turn"])
            boards.append(row)
    decided = {}
    with open(ROOT / "decision-tail.jsonl", encoding="utf-8") as source:
        for line in source:
            if not line.startswith("{"):
                continue
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    assert sorted(decided) == [board["turn"] for board in boards]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
    if sys.platform == "win32":
        pathlib.PosixPath = pathlib.WindowsPath  # the pickle was written on the Linux server
    with open(ROOT / "town-arrival" / "policy.pkl", "rb") as source:
        state = pickle.load(source)
    state = state if isinstance(state, dict) else state.__dict__
    lists = {kind: [turn, list(rows)] for kind, (turn, rows) in state["_me_device_lists"].items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
