"""Extract tests/fixtures/n1b-437-town-monk-1208.json.xz (tests/test_n1b_437_town_monk_1208_recorded.py).

Source: n1-b life-437 (Mindflayer Magic-Eater CL30, build bot-fd23481c9), the incident capture of
its death in the Outpost on 2026-12-08 17:53:15 (turn 10595948) to 白衣の高位修行僧 (race 1173)
(``jsonlog/incidents-n1b-437-175315``, read-only).  The capture has no town-arrival checkpoint;
kept:

- ``boards``: for each decision row from ``FIRST_ROW`` (the ``shop:travel`` off the Magic shop
  after the full-Home sale) to the last, the last state.jsonl.gz line of the row's turn (the board
  the row was decided on), by row number;
- ``decisions``: (row, turn, key, reason, hp, visible hostiles, threat_prediction total, the
  nearest threat_prediction monster's distance or None, threat_tiers or None, last message) of
  every row of bot-decisions.jsonl.gz.

    python tests/extract_n1b_437_town_monk_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-437-175315")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-437-town-monk-1208.json.xz"
FIRST_ROW = 69


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _distance(row):
    monsters = (row.get("threat_prediction") or {}).get("monsters") or []
    return min((monster["distance"] for monster in monsters), default=None)


def main():
    states = _rows("state.jsonl.gz")
    rows = _rows("bot-decisions.jsonl.gz")
    by_turn = {}
    for state in states:
        by_turn[state["turn"]] = state
    boards = {str(number): by_turn[row["turn"]] for number, row in enumerate(rows)
              if number >= FIRST_ROW and row["turn"] in by_turn}
    decisions = [[number, row["turn"], row["key"], row["reason"], row["player"]["hp"],
                  row.get("visible_hostiles"), (row.get("threat_prediction") or {}).get("total"),
                  _distance(row), row.get("threat_tiers"), (row.get("messages") or [None])[-1]]
                 for number, row in enumerate(rows)]
    data = {"boards": boards, "decisions": decisions}
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, ensure_ascii=False).encode("utf-8")))
    print(FIXTURE, FIXTURE.stat().st_size, len(boards))


if __name__ == "__main__":
    main()
