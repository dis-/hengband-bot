"""Extract tests/fixtures/n1b-454-beholder-death-1213/ (tests/test_n1b_454_beholder_death_1213_recorded.py).

Source: n1-b life-454 (Mind Flayer Magic-Eater Lv34, max HP 365), killed by 腐敗ビホルダー (race 1184) on
the Mountain (dungeon 14) 30F at 2026-12-13 13:10 (turn 13440086, build bot-2cf042dd4).  The automatic
incident capture, copied read-only to
C:/hengband/bot-client/jsonlog/incidents-n1b-454-beholder-death-1213/20261213-131000-player-death/:

  snapshots/snapshots-current.jsonl.gz   the live snapshot log's last 16 MiB.  The recorder appends one
                                         gzip member per batch (flight_recorder.record_snapshot_lines,
                                         gzip.open "at"), so the tail is read from the first whole
                                         member header in it.
  decision-tail.jsonl                    the live decisions (turn, reason, key)
  town-arrival/policy.pkl                the absorbed-power lists (``_me_device_lists``) of the town
                                         arrival before the visit

Kept: the first player-turn board of each turn from ``FIRST`` to ``LAST`` that has a live decision, the
first live decision of each, and the lists.

    python tests/extract_n1b_454_beholder_death_1213_fixture.py
"""
import json
import lzma
import pathlib
from pathlib import Path
import pickle
import sys
import zlib

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-454-beholder-death-1213/"
            "20261213-131000-player-death")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-454-beholder-death-1213"
FIRST, LAST = 13439700, 13440086
HEADER = b"\x1f\x8b\x08\x08"


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _tail_lines(path):
    """The JSON rows of every whole gzip member of a tail cut at an arbitrary byte."""
    data = path.read_bytes()
    start = data.find(HEADER)
    text = []
    while start >= 0 and start < len(data):
        engine = zlib.decompressobj(31)
        try:
            text.append(engine.decompress(data[start:]))
        except zlib.error:
            start = data.find(HEADER, start + 1)
            continue
        if not engine.eof:
            break
        start = len(data) - len(engine.unused_data)
    joined = b"".join(text).decode("utf-8", errors="replace")
    for line in joined.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
    # The checkpoint was pickled on Linux; its runtime paths are PosixPath.
    pathlib.PosixPath = pathlib.WindowsPath if sys.platform == "win32" else pathlib.PosixPath
    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with open(ROOT / "decision-tail.jsonl", encoding="utf-8") as source:
        for line in source:
            if not line.startswith("{"):
                continue
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    boards = {}
    for row in _tail_lines(ROOT / "snapshots" / "snapshots-current.jsonl.gz"):
        if row.get("turn", 0) >= LAST - 5:
            # The last rows (the death): their messages are the record of what killed the player.
            print("tail", row.get("type"), row.get("turn"), row.get("player", {}).get("hp"),
                  row.get("messages"))
        if row.get("type") == "player_turn" and row.get("turn") in decided:
            boards.setdefault(row["turn"], row)
    missing = sorted(set(decided) - set(boards))
    assert not missing, missing
    rows = [boards[turn] for turn in sorted(boards)]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    with open(ROOT / "town-arrival" / "policy.pkl", "rb") as source:
        lists = pickle.load(source)["_me_device_lists"]
    _xz(FIXTURE / "me-device-lists.json.xz",
        json.dumps({kind: [turn, list(found)] for kind, (turn, found) in lists.items()}, ensure_ascii=False))
    print(len(rows), rows[0]["turn"], rows[-1]["turn"],
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
