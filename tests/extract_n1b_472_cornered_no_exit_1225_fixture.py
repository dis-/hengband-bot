"""Extract tests/fixtures/n1b-472-cornered-no-exit-1225/ (tests/test_n1b_472_cornered_no_exit_1225_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv34, max HP 649), Angband 35F, the run of 2026-12-25
18:06:15-18:06:24 that the loop detector stopped at turn 7124667.  ROOT holds read-only copies from
the viewing server (``SOURCES``: name and sha256): the life's ``state.jsonl`` and the decisions of the
capture 20261225-180628-loop-detected; ``control-*`` are the player-turn boards and the decisions of the
same life at 14:35:03, cut by turn from jsonlog/snapshots/snapshots-current.jsonl.gz and bot-decisions.jsonl.1.

Kept: every player-turn board of the 18:06 run with its live decision (sequence, turn, reason, key; not the
skill screen read on the first board before its blow),
and as the control the fifteen boards (turns 7118299-7118378, 35F) of its melee with a ヤング万色ドラゴン.

    python tests/extract_n1b_472_cornered_no_exit_1225_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/n1b-472-cornered-no-exit-1225")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-cornered-no-exit-1225"
SOURCES = {
    "state.jsonl": "3e5ae7cd43606072e088f317c152080211a2ad2985920f9ba8a26ed2cbcd4d90",
    "bot-decisions.jsonl.gz": "f017c6a18e60b6101cdd3f36b1fc8dfb829668a9339c980fd25246be5797df0c",
    "control-state.jsonl.gz": "ba66cfdf524cb98ce7d36d4c4f972823216a18421a8c6815916b65728ce0c83a",
    "control-decisions.jsonl.gz": "4473320c5e649262b54799b9de9e67410b190dbcbd703192ed553ed19badd592",
}
RUN = range(7124088, 7124668)
CONTROL = range(7118299, 7118379)


def _rows(name):
    with (gzip.open if name.endswith(".gz") else open)(ROOT / name, "rt", encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _pairs(state, decisions, turns, start):
    """(board, [sequence, turn, reason, key]) of each posted decision on ``turns`` from ``start``."""
    boards = {}
    for row in _rows(state):
        if row.get("type") == "player_turn" and row["turn"] in turns:
            boards.setdefault(row["turn"], row)
    return [(boards[row["turn"]], [row["decision_sequence"], row["turn"], row["reason"], row["key"]])
            for row in _rows(decisions)
            if row.get("turn") in boards and row.get("key") and row["time"] >= start
            and not row["reason"].startswith("periodic:")]


def main():
    for name, digest in SOURCES.items():
        found = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        assert found == digest, (name, found)
    FIXTURE.mkdir(parents=True, exist_ok=True)
    for name, pairs in (
            ("run", _pairs("state.jsonl", "bot-decisions.jsonl.gz", RUN, "2026-12-25T18:06")),
            ("control", _pairs("control-state.jsonl.gz", "control-decisions.jsonl.gz", CONTROL, ""))):
        _xz(FIXTURE / f"{name}-boards.jsonl.xz",
            "".join(json.dumps(board, ensure_ascii=False) + "\n" for board, _live in pairs))
        _xz(FIXTURE / f"{name}-live.json.xz", json.dumps([live for _board, live in pairs], ensure_ascii=False))
        print(name, len(pairs))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
