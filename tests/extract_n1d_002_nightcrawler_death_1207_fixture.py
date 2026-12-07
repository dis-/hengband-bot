"""Extract tests/fixtures/n1d-002-nightcrawler-death-1207/ (tests/test_n1d_002_nightcrawler_death_1207_recorded.py).

Source: n1-d life-002 (Zombie Magic-Eater Lv36, max HP 620), killed by ナイトクローラー on 鉄獄 49F at
2026-12-07 16:52 (turn 3528051, build bot-1092e1397).  The automatic incident capture, copied read-only
from the viewing server's ~/hengbot-soak/n1-d/life-002/ to
C:/hengband/bot-client/jsonlog/incidents-n1d-002-165227/:

  20261207-165227-exit-no-marker/state.jsonl.gz          the boards (the 49F visit from its arrival,
                                                         3527831, to the last board, 3528051)
  20261207-165227-exit-no-marker/bot-decisions.jsonl.gz  the live decisions (turn, reason, key)
  20261207-165224-player-death/town-arrival/policy.pkl   the absorbed-power lists (``_me_device_lists``)
                                                         of the town arrival before the visit

Kept: the first player-turn board of each 49F turn from ``FIRST``, the first live decision of each, and
the lists.

    python tests/extract_n1d_002_nightcrawler_death_1207_fixture.py
"""
import gzip
import json
import lzma
import pathlib
from pathlib import Path
import pickle
import sys

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1d-002-165227")
FIXTURE = Path(__file__).with_name("fixtures") / "n1d-002-nightcrawler-death-1207"
FIRST, LAST = 3527831, 3528051


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        for line in source:
            if line.strip():
                yield json.loads(line)


def main():
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
    # The checkpoint was pickled on Linux; its runtime paths are PosixPath.
    pathlib.PosixPath = pathlib.WindowsPath if sys.platform == "win32" else pathlib.PosixPath
    FIXTURE.mkdir(parents=True, exist_ok=True)
    stop = ROOT / "20261207-165227-exit-no-marker"
    boards = {}
    for row in _lines(stop / "state.jsonl.gz"):
        if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST:
            boards.setdefault(row["turn"], row)
    decided = {}
    for row in _lines(stop / "bot-decisions.jsonl.gz"):
        if FIRST <= row["turn"] <= LAST and row["turn"] not in decided:
            decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    assert sorted(decided) == sorted(boards), (sorted(decided), sorted(boards))
    rows = [boards[turn] for turn in sorted(boards)]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    with open(ROOT / "20261207-165224-player-death" / "town-arrival" / "policy.pkl", "rb") as source:
        lists = pickle.load(source)["_me_device_lists"]
    _xz(FIXTURE / "me-device-lists.json.xz",
        json.dumps({kind: [turn, list(found)] for kind, (turn, found) in lists.items()}, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
