"""Extract tests/fixtures/n1b-427-repetition-night-1202/ (tests/test_n1b_427_repetition_night_1202_recorded.py).

Source: n1-b life-427 (Magic-Eater Lv35, HP 539), live on build bot-825a13bcc, resumed after the
2026-12-02 23:14:05 stop town:blocked:destruction-means-spent-loop.  Read-only copies in
C:/hengband-backups/pdca/captures/deep-leave-churn-1202/n1b-427/ (a live tail of
~/hengbot-soak/n1-b/life-427/state.jsonl and the bot-decisions rows, 23:21 - 23:24):

  live2-boards.jsonl.gz  the boards
  live2-rows.jsonl.gz    the rows (turn, floor, reason, key, return trigger, departure_block)

Kept: the town board of turn 5500944 (23:23:29), where live read Recall under
town:repetition-depart:recall with departure_block failed ["destruction_staff_settled"], and its
live (turn, reason, key).

    python tests/extract_n1b_427_repetition_night_1202_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-leave-churn-1202/n1b-427")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-427-repetition-night-1202"
TURN = 5500944


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    live = None
    with gzip.open(ROOT / "live2-rows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["turn"] == TURN and row["r"] == "town:repetition-depart:recall":
                live = (row["turn"], row["r"], row["k"])
    board = None
    with gzip.open(ROOT / "live2-boards.jsonl.gz", "rt", encoding="utf-8") as source:
        try:
            for line in source:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") == "player_turn" and row["turn"] == TURN:
                    board = json.dumps(row, ensure_ascii=False)
                    break
        except EOFError:
            pass
    _xz(FIXTURE / "board.json.xz", board)
    _xz(FIXTURE / "live-decision.json.xz", json.dumps(live, ensure_ascii=False))
    print(live, sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
