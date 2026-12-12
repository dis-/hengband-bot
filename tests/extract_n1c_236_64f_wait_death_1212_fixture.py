"""Extract tests/fixtures/n1c-236-64f-wait-death-1212/ (tests/test_n1c_236_64f_wait_death_1212_recorded.py).

Source: n1-c life-236 (Zombie Magic-Eater Lv37, max HP 556), killed on 鉄獄 64F at 2026-12-12
10:09:18 (turn 5015392) by 『八岐大蛇』 (fire and disenchantment breaths) on the board after an
'emergency:wait'.  Read-only cuts of ~/hengbot-soak/n1-c/life-236/ into the worktree's
jsonlog/incidents-n1c-236/ (turns 5007476-5015392: the town visit's arrival to the death):

  state-visit.jsonl.gz      the rows of state.jsonl in those turns
                            (grep -E '"turn":50(0[7-9]|1[0-5])[0-9]{3}' state.jsonl, then the range)
  decisions-visit.jsonl     [turn, reason, key] of jsonlog/bot-decisions.jsonl in those turns
  town-arrival/policy.pkl   jsonlog/town-arrival/20261212-100642.639387530-turn5007476/policy.pkl:
                            the absorbed-power lists (``_me_device_lists``)

Kept: the first player-turn board of each 64F turn from FIRST (5014705, the start of the death
capture's own state tail, captures/20261212-100923-exit-no-marker/state.jsonl.gz; the visit landed
at 5008181) to the death, the first live decision of each, and the lists.

    python tests/extract_n1c_236_64f_wait_death_1212_fixture.py
"""
import gzip
import json
import lzma
import pathlib
import pickle
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1c-236"
ARRIVAL = ROOT / "town-arrival" / "policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-236-64f-wait-death-1212"
DEPTH = 64
FIRST = 5014705


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    with gzip.open(ROOT / "state-visit.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if (row.get("type") == "player_turn" and row["floor"]["level"] == DEPTH
                    and row["turn"] >= FIRST):
                boards.setdefault(row["turn"], row)
    decided = {}
    with open(ROOT / "decisions-visit.jsonl", encoding="utf-8") as source:
        for line in source:
            turn, reason, key = json.loads(line)
            if turn in boards and turn not in decided:
                decided[turn] = (turn, reason, key)
    assert sorted(decided) == sorted(boards), sorted(set(boards) ^ set(decided))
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
