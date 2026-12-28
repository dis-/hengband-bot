"""Extract tests/fixtures/n1c-253-lava-pocket-1228/ (tests/test_n1c_253_lava_pocket_1228_recorded.py).

Source: n1-c life-253 (Zombie Magic-Eater Lv29, build bot-2b5aabf3b), Angband 38F, random quest 45,
2026-12-28 14:41:20-14:41:34 (stopped at 14:42:13, stationary:exhausted:wait).  Server
~/hengbot-soak/n1-c/life-253 (read-only), copied to one directory:

  boards.jsonl.gz       the player boards of jsonlog/snapshots/snapshots-current.jsonl.gz
  rows.jsonl.gz         the decision rows of jsonlog/bot-decisions.jsonl
  policy-state.json.gz  the capture's (captures/20261228-144216-stationary-exhausted-wait): the
                        absorbed-power lists (``_me_device_lists``) and the casts made on this floor visit before FIRST
                        (``_me_power_floor``'s ``uses``)

Kept: every decision from FIRST to LAST with its board, the lists and those casts.

    python tests/extract_n1c_253_lava_pocket_1228_fixture.py <directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-253-lava-pocket-1228"
FIRST, LAST = 53163, 53272  # FIRST detects the wall-passer that keeps the orcs' pocket (anaguma) off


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
    for row in _rows(source / "boards.jsonl.gz"):
        if row.get("type", "player_turn") == "player_turn":
            boards.setdefault(row["turn"], row)
    decisions = [(row["decision_sequence"], row["turn"], row["reason"], row["key"])
                 for row in _rows(source / "rows.jsonl.gz")
                 if FIRST <= row.get("decision_sequence", -1) <= LAST]
    assert [row[0] for row in decisions] == list(range(FIRST, LAST + 1))
    turns = sorted({row[1] for row in decisions})
    assert not [turn for turn in turns if turn not in boards]
    _xz("boards.jsonl.xz", "\n".join(json.dumps(boards[turn], ensure_ascii=False) for turn in turns) + "\n")
    _xz("live-decisions.json.xz", json.dumps(decisions, ensure_ascii=False))
    with gzip.open(source / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    lists = _find(state, "_me_device_lists")
    casts = [use for use in _find(state, "_me_power_floor")["uses"] if use["turn"] < turns[0]]
    _xz("me-power-uses.json.xz", json.dumps(casts, ensure_ascii=False))
    _xz("me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(turns), len(decisions), len(casts), json.dumps(lists, ensure_ascii=False)[:600],
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
