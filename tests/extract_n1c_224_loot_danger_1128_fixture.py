"""Extract tests/fixtures/n1c-224-loot-danger-1128/ (tests/test_n1c_224_loot_danger_1128_recorded.py).

Source: n1-c life-224 (Magic-Eater Lv47, Angband 95F, died 2026-11-28 21:11:37), read-only copies
in C:/hengband-backups/pdca/captures/n1c-224-loot-danger-1128/:

  n1c-224-snapshots-current-20261128-211137.jsonl.gz
                                  the viewing server's snapshot log ``snapshots-current.jsonl.gz``
                                  of the life: the 95F floor from its arrival (9050261) to the
                                  death board (9050926)
  n1c-224-decisions-tail400.jsonl the last 400 rows of ``jsonlog/bot-decisions.jsonl`` (the live
                                  decisions of the floor)
  n1c-224-me-device-lists-9002081.json
                                  the absorbed-power lists of the town-arrival checkpoint
                                  20261128-211050 (policy.pkl ``_me_device_lists``, turn 9002081)

Kept: the floor's player-turn boards, the floor's live (turn, reason, key) and the lists,
xz-compressed.

    python tests/extract_n1c_224_loot_danger_1128_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-224-loot-danger-1128")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-224-loot-danger-1128"
FIRST, LAST = 9050261, 9050926


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(exist_ok=True)
    boards = []
    with gzip.open(ROOT / "n1c-224-snapshots-current-20261128-211137.jsonl.gz", "rt",
                   encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST:
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-95f.jsonl.xz", "\n".join(boards) + "\n")
    decided = []
    for line in (ROOT / "n1c-224-decisions-tail400.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if FIRST <= row["turn"] <= LAST:
            decided.append([row["turn"], row["reason"], row["key"]])
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(decided, ensure_ascii=False))
    _xz(FIXTURE / "me-device-lists.json.xz",
        (ROOT / "n1c-224-me-device-lists-9002081.json").read_text(encoding="utf-8"))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
