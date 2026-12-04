"""Extract tests/fixtures/n1b-428-cornered-melee-1205/ (tests/test_n1b_428_cornered_melee_1205_recorded.py).

Source: n1-b life-428 (Klackon Magic-Eater Lv13, max HP 174), killed on 迷宮 10F by
チーターマン『アリエス』 at 2026-12-04 21:11 (turn 1130183).  Read-only copies in
C:/hengband-backups/pdca/captures/n1b-428-cornered-melee-1205/ (cut on the viewing server from
~/hengbot-soak/n1-b/life-428/jsonlog/):

  floor-boards.jsonl     snapshots/snapshots-current.jsonl.gz, the rows of turns 1128900-1130200
                         (the whole 10F visit, from the landing at 1128991)
  floor-decisions.jsonl  bot-decisions.jsonl from 1128991 (turn, reason, key)
  me-lists.json          the absorbed-power lists (``_me_device_lists``) of the capture's
                         town-arrival/policy.pkl (1127814)

Kept: the player-turn boards of the two windows the test replays -- the landing to the second
sensed-T1 teleport (1128991-1129522) and the second episode (1129849-1129874) -- the first
live decision of each board's turn, and the lists.

    python tests/extract_n1b_428_cornered_melee_1205_fixture.py
"""
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-428-cornered-melee-1205")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-428-cornered-melee-1205"
WINDOWS = ((1128991, 1129522), (1129849, 1129874))


def _kept(turn):
    return any(first <= turn <= last for first, last in WINDOWS)


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    with open(ROOT / "floor-boards.jsonl", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and _kept(row["turn"]):
                boards.setdefault(row["turn"], row)
    decided = {}
    with open(ROOT / "floor-decisions.jsonl", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if _kept(row["turn"]) and row["turn"] not in decided:
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    assert sorted(decided) == sorted(boards), (sorted(decided), sorted(boards))
    rows = [boards[turn] for turn in sorted(boards)]
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    lists = json.loads((ROOT / "me-lists.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
