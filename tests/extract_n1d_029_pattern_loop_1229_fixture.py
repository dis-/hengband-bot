"""Extract tests/fixtures/n1d-029-pattern-loop-1229/ (tests/test_n1d_029_pattern_loop_1229_recorded.py).

Source: n1-d life-029 (Magic-Eater Lv40, build bot-c38834aa3), dungeon 14 48F, 2026-12-29
08:26:03-08:26:07.  Server ~/hengbot-soak/n1-d/life-029/captures/20261229-082608-loop-detected
(read-only), copied to one directory: state.jsonl.gz (boards), bot-decisions.jsonl.gz (rows) and
policy-state.json.gz (the absorbed-power lists ``_me_device_lists``, and the casts made on this floor
visit before FIRST, ``_me_power_floor``'s ``uses``).

Kept: every decision from FIRST to LAST with its board, in recorded order (a refused step passes no turn, so one turn has
several boards).

    python tests/extract_n1d_029_pattern_loop_1229_fixture.py <directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-029-pattern-loop-1229"
FIRST, LAST = 27660, 27690


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def _xz(name, text):
    (FIXTURE / name).write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _find(value, name):
    if isinstance(value, dict):
        if name in value:
            return value[name]
        value = list(value.values())
    if isinstance(value, list):
        for each in value:
            found = _find(each, name)
            if found is not None:
                return found
    return None


def main(source):
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    for row in _rows(source / "state.jsonl.gz"):
        if row["type"] == "player_turn":
            boards.setdefault(row["turn"], []).append(row)
    decisions = [(row["decision_sequence"], row["turn"], row["reason"], row["key"])
                 for row in _rows(source / "bot-decisions.jsonl.gz")
                 if FIRST <= row.get("decision_sequence", -1) <= LAST and row["key"]]
    turns = sorted({row[1] for row in decisions})
    kept = [board for turn in turns for board in boards[turn]]
    _xz("boards.jsonl.xz", "\n".join(json.dumps(board, ensure_ascii=False) for board in kept) + "\n")
    _xz("live-decisions.json.xz", json.dumps(decisions, ensure_ascii=False))
    with gzip.open(source / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    casts = [use for use in _find(state, "_me_power_floor")["uses"] if use["turn"] < turns[0]]
    _xz("me-power-uses.json.xz", json.dumps(casts, ensure_ascii=False))
    _xz("me-device-lists.json.xz", json.dumps(_find(state, "_me_device_lists"), ensure_ascii=False))
    print(len(casts), "casts")
    for board in kept:
        print(board["turn"], board["player"]["y"], board["player"]["x"], board.get("messages"))
    print(len(decisions), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
