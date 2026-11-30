"""Freeze the n1-c life-227 50F+ churn boards (tests/test_deep_stuck_one_answer_1201_recorded.py).

Source: the viewing Magic-Eater n1-c life-227 (Zombie, Lv 41-42), Angband 50-90F,
2026-11-30 23:01 - 2026-12-01 00:21.  Copied read-only from the viewing server to
C:/hengband-backups/pdca/captures/deep-stuck-one-answer-1201 (the scripts that cut them on the
server are kept beside them: floor_extract_on_server.py, ll20_extract_on_server.py,
extract_on_server.py):

  dsoa_floor_stuck.json.gz  the player-turn boards of each stuck floor, from its first board to
                            three boards past the recorded stuck:recall-escape
                            (~/hengbot-soak/n1-c/life-227/jsonlog/snapshots/)
  dsoa_floor_cast.json.gz   the same for the failed-cast (deep-teleport:recall) floors and the
                            00:16 livelock floor
  dsoa_floor_ll20.json.gz   the 00:20 livelock floor after the process restart (turn 6913004 on)
  capture-60.json.gz        the decision rows of the last 60 boards of each (the saved copy
                            ~/hengbot-soak/saved-copies/n1c-227-deep-churn-1201/
                            decisions-2255-0030.jsonl.gz, its copy.log "rows 36450")

The fixture keeps, per case, the boards from ``FIRST`` (the floor's first board, or the tail named
below) to two boards past the recorded one, and that board's recorded reason.  The absorbed
power lists are not in the capture (the executor attaches them to its own boards only); the
test's are n1-c life-216's (tests/fixtures/n1c-216-deep-recall-1116.pkl.xz), copied in here as
``device_lists`` (DECLARED CONSTRUCTED in the test).  Only this extraction tool reads the copies;
the committed test reads the fixture.
"""

from __future__ import annotations

import gzip
import json
import lzma
import pickle
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-stuck-one-answer-1201")
OUTPUT = Path(__file__).with_name("fixtures") / "deep-stuck-one-answer-1201.json.gz"
LISTS = Path(__file__).with_name("fixtures") / "n1c-216-deep-recall-1116.pkl.xz"
# case: (source part, boards before the recorded one kept; None: the whole floor)
CASES = {
    "stuck-2346": ("stuck", None),
    "stuck-2356": ("stuck", None),
    "stuck-0002": ("stuck", None),
    "cast-2323": ("cast", None),
    "cast-2350": ("cast", None),
    "cast-0000": ("cast", None),
    "livelock-0016": ("cast", 60),   # the floor's 1402 boards: the last 60 before the trip
    "livelock-0020": ("ll20", None),
}
AFTER = 2
# The recorded reason where capture-60 holds none for the board (its 00:16 rows were cut from the
# restarted process's file): the saved decision copy's row at 00:16:11, turn 6907033.
RECORDED = {"livelock-0016": ["livelock:recall-escape"]}


def main():
    sources = {part: json.load(gzip.open(ROOT / f"dsoa_floor_{part}.json.gz", "rt", encoding="utf-8"))
               for part in ("stuck", "cast", "ll20")}
    live = json.load(gzip.open(ROOT / "capture-60.json.gz", "rt", encoding="utf-8"))
    cases = {}
    for name, (part, tail) in CASES.items():
        case = sources[part][name]
        target = case["target"]
        boards = case["boards"]
        index = max(i for i, board in enumerate(boards) if board["turn"] <= target)
        first = 0 if tail is None else max(0, index - tail)
        recorded = ([row["reason"] for row in live[name]["decisions"] if row["turn"] == target]
                    or RECORDED.get(name, []))
        cases[name] = {"target": target, "recorded": recorded,
                       "boards": boards[first:index + 1 + AFTER]}
        print(name, len(cases[name]["boards"]), recorded)
    # The lists of the absorbed powers: n1-c life-216's (the fixture of that test).
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy
    restored = restore_checkpoint_bytes(
        HengbotPolicy, pickle.loads(lzma.decompress(LISTS.read_bytes()))["checkpoint"])
    lists = {kind: [dict(row) for row in rows]
             for kind, (_turn, rows) in restored._me_device_lists.items()}
    fixture = {"source": str(ROOT), "cases": cases, "device_lists": lists}
    with gzip.open(OUTPUT, "wt", encoding="utf-8", newline="\n") as stream:
        json.dump(fixture, stream, ensure_ascii=False, sort_keys=True)
    print(OUTPUT.name, OUTPUT.stat().st_size)


if __name__ == "__main__":
    main()
