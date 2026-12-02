"""Extract tests/fixtures/n1b-427-night-lists-1202/ (tests/test_n1b_427_night_lists_1202_recorded.py).

Source: n1-b life-427 (Magic-Eater Lv35, HP 539), live on build bot-825a13bcc, 2026-12-02 23:22:19
- 23:22:35: the inn's night before the recall to a 50F+ dive (depart:inn-refill:destruction:rest,
turn 5402830), the recall read without the absorbed lists shown again, and the 54F arrival
(turn 5450621) reading the means-spent Recall on its first board.  Read-only copies in
C:/hengband-backups/pdca/captures/deep-leave-churn-1202/n1b-427/ (live2-boards.jsonl.gz,
live2-rows.jsonl.gz: a live tail of ~/hengbot-soak/n1-b/life-427/state.jsonl and the
bot-decisions rows, 23:21 - 23:24).

Kept: the town boards of turns 5450008 - 5450275 (the board after the night to the recall read)
and their live (turn, reason, key).

    python tests/extract_n1b_427_night_lists_1202_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-leave-churn-1202/n1b-427")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-427-night-lists-1202"
FIRST, LAST = 5450008, 5450275


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with gzip.open(ROOT / "live2-rows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["f"][1] == 0:
                decided.setdefault(row["turn"], (row["turn"], row["r"], row["k"]))
    boards, seen = [], set()
    with gzip.open(ROOT / "live2-boards.jsonl.gz", "rt", encoding="utf-8") as source:
        try:
            for line in source:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") == "player_turn" and row["turn"] in decided and row["turn"] not in seen:
                    seen.add(row["turn"])
                    boards.append(json.dumps(row, ensure_ascii=False))
        except EOFError:
            pass
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
