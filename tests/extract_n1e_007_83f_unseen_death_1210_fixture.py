"""Extract tests/fixtures/n1e-007-83f-unseen-death-1210/ (tests/test_deep_leave_80f_1210_recorded.py).

Source: n1-e life-007 (Magic-Eater Lv42, max HP 715), killed on 鉄獄 83F at 2026-12-09 22:22:33
(turn 5809560) by an unseen caster (はぐれメタル: Fire Ball, Fire Ball, 純ログルス) while its Recall
counted down.  Read-only copies cut from ~/hengbot-soak/n1-e/life-007/ into the worktree's
jsonlog/incidents-n1e-007-222241/:

  20261209-222241-exit-no-marker/state.jsonl.gz          the boards (town tail + the 83F visit)
  20261209-222241-exit-no-marker/bot-decisions.jsonl.gz  the decisions (turn, reason, key)
  town-arrival/20261209-222219.713855341-turn5808243/policy.pkl   the absorbed-power lists

Kept: the first player-turn board of each 83F turn (5809491-5809560, the whole visit), the first
live decision of each, and the lists.

    python tests/extract_n1e_007_83f_unseen_death_1210_fixture.py
"""
import gzip
import json
import lzma
import pathlib
import pickle
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1e-007-222241"
CAPTURE = ROOT / "20261209-222241-exit-no-marker"
ARRIVAL = ROOT / "town-arrival" / "20261209-222219.713855341-turn5808243" / "policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-007-83f-unseen-death-1210"
DEPTH = 83
FIRST_TURN = 5809491  # the landing (an earlier 83F visit's boards share the floor key)


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if (row.get("type") == "player_turn" and row["floor"]["level"] == DEPTH
                    and row["turn"] >= FIRST_TURN):
                boards.setdefault(row["turn"], row)
    decided = {}
    with gzip.open(CAPTURE / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["turn"] in boards and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    assert sorted(decided) == sorted(boards), (sorted(decided), sorted(boards))
    rows = [boards[turn] for turn in sorted(boards)]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    pathlib.PosixPath = pathlib.WindowsPath  # the checkpoint was pickled on Linux
    with open(ARRIVAL, "rb") as source:
        state = pickle.load(source)
    lists = {kind: [turn, list(found)] for kind, (turn, found) in state["_me_device_lists"].items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
