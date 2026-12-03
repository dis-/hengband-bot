"""Extract tests/fixtures/n1c-228-town-rest-1203/ (tests/test_n1c_228_town_rest_1203_recorded.py).

Source: n1-c life-228 (zombie Magic-Eater Lv50, HP 1028, build 6680a7f3a), live 2026-12-03
06:34:01 (turn 39062906): the night before the recall to the 50F+ dive
(``depart:inn-refill:destruction:rest`` '3r<ESC>'); the board after it was turn 39100002, 37,096
game turns later.  Read-only copies in C:/hengband-backups/pdca/captures/ring-floor-inn-1203/
(cut from a live tail of ~/hengbot-soak/n1-c/life-228/state.jsonl and the bot-decisions rows on
the viewing server):

  rfi-town-boards-0628.jsonl.gz  the town and Angband 70-84F player_turn boards of 06:28-06:38
  rfi-town-rows.jsonl.gz         the bot-decisions rows of turns 39061900 - 39150600 (turn,
                                 sequence, reason, key, floor, position, visit stage)

Kept: the first board of turn 39062906 (the decided one) and the live rows of the night.

    python tests/extract_n1c_228_town_rest_1203_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/ring-floor-inn-1203")
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-town-rest-1203"
NIGHT = 39062906


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    board = None
    with gzip.open(ROOT / "rfi-town-boards-0628.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and row["turn"] == NIGHT:
                board = row
                break
    rows = []
    with gzip.open(ROOT / "rfi-town-rows.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row["r"] and row["r"].startswith("depart:inn-refill:destruction"):
                rows.append([row["turn"], row["r"], row["k"]])
    _xz(FIXTURE / "board.json.xz", json.dumps(board, ensure_ascii=False))
    _xz(FIXTURE / "live-nights.json.xz", json.dumps(rows, ensure_ascii=False))
    print(len(rows), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
