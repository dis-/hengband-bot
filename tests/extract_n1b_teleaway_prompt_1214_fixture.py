"""Extract tests/fixtures/n1b-teleaway-prompt-1214/ (tests/test_n1b_teleaway_prompt_1214.py).

Source: n1-b life-457 (Golem Magic-Eater Lv20, 迷宮 = dungeon 4, 16F, build bot-04840b922), the
stuck-prompt stop of 2026-12-14 05:02 (turn 1043944).  The incident capture, copied read-only to
C:/hengband/bot-client/jsonlog/incidents-n1b-teleaway-prompt-1214/n1b-stuck-teleaway-050254/:

  state.jsonl.gz          the boards the bot read (one JSON row each)
  bot-decisions.jsonl.gz  the decisions (sequence, turn, reason, key)
  bot-stderr.log          the stop line (``<stuck-prompt> ... phase=admission ... invalid
                          Magic-Eater device attack``)

Kept: the first player-turn board of the stop's turn (read right after the Teleportation scroll
landed the player at (12,2)) and the live decisions of that turn.  The absorbed-power lists the
bot read after its restart (``bA``/``bB``/``bC``) are not in the capture; the test declares them.

    python tests/extract_n1b_teleaway_prompt_1214_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-teleaway-prompt-1214/n1b-stuck-teleaway-050254")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-teleaway-prompt-1214"
TURN = 1043944


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.startswith("{")]


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    board = next(row for row in _rows("state.jsonl.gz")
                 if row.get("type") == "player_turn" and row.get("turn") == TURN)
    decided = [[row["decision_sequence"], row["reason"], row["key"]]
               for row in _rows("bot-decisions.jsonl.gz") if row.get("turn") == TURN]
    _xz(FIXTURE / "board.json.xz", json.dumps(board, ensure_ascii=False))
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(decided, ensure_ascii=False))
    print(board["player"]["y"], board["player"]["x"], decided,
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
