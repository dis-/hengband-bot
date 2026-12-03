"""Extract tests/fixtures/n1c-228-healing-reserve-1203/ (tests/test_healing_reserve_1203_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv50, HP 915-990, Angband 82-95F), live 2026-12-03
11:1x-14:5x.  Read-only copies in
C:/hengband-backups/pdca/captures/n1c-228-healing-stock-1203/ (cut on the viewing server from
~/hengbot-soak/n1-c/life-228/jsonlog/snapshots and bot-decisions.jsonl*):

  windows.jsonl.gz       {"kind": "board", "board": ...} player_turn boards and {"kind": "row",
                         turn, seq, reason, key} decision rows of the 60 decisions on the same
                         floor before each Healing quaff of 2026-12-03 11:10-15:00
  me-lists-arrival.json  the absorbed-power lists of life-228 (its 14:38 town arrival policy.pkl)

Kept: the last ``WINDOW`` boards on the quaff's floor up to each quaff board, one board per
decided turn, the live (turn, reason, key) of each (the decision's last row) and the lists: four
at 82-87F before the 95F preparation and four after it (the stock owned 1-3 of the 30 on each).
The quaffs 41400690 and 41403577 are not kept: a fresh policy reads their floor as new there (its
detect-all answers before and after the fix), so their window does not replay the live board.

    python tests/extract_n1c_228_healing_reserve_1203_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-228-healing-stock-1203")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-healing-reserve-1203"
QUAFFS = (41354660, 41403555, 41406288, 41708307, 42020309, 42033493, 42173771, 42302160)
WINDOW = 6


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, rows = {}, {}
    with gzip.open(ROOT / "windows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["kind"] == "board":
                boards[row["board"]["turn"]] = row["board"]
            else:
                rows.setdefault(row["turn"], []).append((row["seq"], row["reason"], row["key"]))
    turns = sorted(boards)
    kept = set()
    for quaff in QUAFFS:
        level = boards[quaff]["floor"]["level"]
        window = [turn for turn in turns if turn <= quaff][-WINDOW:]
        window = [turn for turn in window if boards[turn]["floor"]["level"] == level]
        kept.update(window)
        print(quaff, "from", window[0], len(window))
    kept = sorted(kept)
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(json.dumps(boards[turn], ensure_ascii=False) for turn in kept) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz",
        json.dumps([(turn, *sorted(rows[turn])[-1][1:]) for turn in kept], ensure_ascii=False))
    lists = json.loads((ROOT / "me-lists-arrival.json").read_text(encoding="utf-8"))
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(kept), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
