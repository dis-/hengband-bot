"""Extract tests/fixtures/n1d-006-90f-teleport-death-1209/ (tests/test_n1d_006_90f_teleport_death_1209_recorded.py).

Source: n1-d life-006 (Magic-Eater Lv41, max HP 732, permanent speed +2), killed on 鉄獄 90F at
2026-12-09 22:54:57 (turn 3482985) by 万色ワイアーム after a Teleportation.  Read-only copies cut
from ~/hengbot-soak/n1-d/life-006/ into the worktree's jsonlog/incidents-n1d-006-225500/:

  captures/20261209-225500-exit-no-marker/state.jsonl.gz          the boards (town tail + the 90F visit)
  captures/20261209-225500-exit-no-marker/bot-decisions.jsonl.gz  the decisions (turn, reason, key)
  town-arrival/20261209-225426.141382114-turn3479803/policy.pkl   the absorbed-power lists
                                                                  (``_me_device_lists``, read in town at
                                                                  3479635-3479722)

Kept: the first player-turn board of each 90F turn (3482461-3482985, the whole visit), the first
live decision of each, and the lists.

    python tests/extract_n1d_006_90f_teleport_death_1209_fixture.py
"""
import gzip
import json
import lzma
import pathlib
import pickle
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1d-006-225500"
CAPTURE = ROOT / "captures" / "20261209-225500-exit-no-marker"
ARRIVAL = ROOT / "town-arrival" / "20261209-225426.141382114-turn3479803" / "policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1d-006-90f-teleport-death-1209"
DEPTH = 90


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    with gzip.open(CAPTURE / "state.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and row["floor"]["level"] == DEPTH:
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
