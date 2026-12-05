"""Extract tests/fixtures/n1e-002-destruction-retry-1206/ (tests/test_n1e_002_destruction_retry_1206_recorded.py).

Source: n1-e life-002 (Zombie Magic-Eater Lv40, max HP 716), killed on 鉄獄 90F at 2026-12-06 00:59
(turn 5055581).  Read-only copies in C:/hengband-backups/pdca/captures/n1e-002-destruction-retry-1206/
(cut on the viewing server from ~/hengbot-soak/n1-e/life-002/):

  floor-boards.jsonl     state.jsonl, the rows from turn 5055290 (the town's Recall wait and the
                         whole 90F visit, 5055561-5055581)
  floor-decisions.jsonl  jsonlog/bot-decisions.jsonl from 5055290 (turn, reason, key)
  me-lists.json          the absorbed-power lists (``_me_device_lists``) of the capture's
                         town-arrival/policy.pkl (5052765)

Kept: the first player-turn board of each 90F turn, the first live decision of each, and the lists.

    python tests/extract_n1e_002_destruction_retry_1206_fixture.py
"""
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1e-002-destruction-retry-1206")
FIXTURE = Path(__file__).with_name("fixtures") / "n1e-002-destruction-retry-1206"
FIRST, LAST = 5055561, 5055581


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    with open(ROOT / "floor-boards.jsonl", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST:
                boards.setdefault(row["turn"], row)
    decided = {}
    with open(ROOT / "floor-decisions.jsonl", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["turn"] not in decided:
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
