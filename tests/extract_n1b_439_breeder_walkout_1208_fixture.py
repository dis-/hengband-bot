"""Extract tests/fixtures/n1b-439-breeder-walkout-1208.json.xz (tests/test_n1b_439_breeder_walkout_1208_recorded.py).

Source: n1-b life-439 and life-440 (Mindflayer Magic-Eater Lv7 and Lv8, build bot-e47a19060), the
deaths to giant white mice on Yeek cave 1F (2026-12-08 19:21 and 19:24), the incident captures
``jsonlog/incidents-n1b-439-192059`` and ``jsonlog/incidents-n1b-440-192450`` (read-only).  Kept per
life:

- ``boards``: the state.jsonl.gz rows that have a decision row, in order (the captures keep the
  last 132 and 178 boards and the last 165 and 117 decisions; both end on the death board, so the
  two lists are paired from their ends: every pair has the same turn);
- ``decisions``: (turn, key, reason) of bot-decisions.jsonl.gz for those boards, in the same order.

    python tests/extract_n1b_439_breeder_walkout_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

CAPTURES = {"439": Path("C:/hengband/bot-client/jsonlog/incidents-n1b-439-192059"),
            "440": Path("C:/hengband/bot-client/jsonlog/incidents-n1b-440-192450")}
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-439-breeder-walkout-1208.json.xz"


def _rows(root, name):
    with gzip.open(root / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    data = {}
    for life, root in CAPTURES.items():
        boards, rows = _rows(root, "state.jsonl.gz"), _rows(root, "bot-decisions.jsonl.gz")
        count = min(len(boards), len(rows))
        boards, rows = boards[-count:], rows[-count:]
        assert all(board["turn"] == row["turn"] for board, row in zip(boards, rows))
        data[life] = {"boards": boards,
                      "decisions": [[row["turn"], row["key"], row["reason"]] for row in rows]}
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
