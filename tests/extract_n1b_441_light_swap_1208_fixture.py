"""Extract tests/fixtures/n1b-441-light-swap-1208.json.xz (tests/test_n1b_441_light_swap_1208_recorded.py).

Source: n1-b life-441 (Mindflayer Magic-Eater CL9, build bot-306729239), the incident capture of
the 2026-12-08 20:41:19 stop town:blocked:stage-deadline:equipment
(``jsonlog/incidents-n1b-441-204119``, read-only).  The capture has no town-arrival checkpoint;
kept:

- ``boards``: state.jsonl.gz rows by index: 122 the arrival in town (turn 631950, the
  ``fundraise:ascend`` board), 125 the ``~f`` skill list, 126 the lantern worn (631951, the first
  ``wield-light``), 127 the torch worn (631959), 128 the lantern worn again (631967);
- ``decisions``: (sequence, turn, key, reason) of bot-decisions.jsonl.gz rows 157-178 (the ascend,
  the skill list, the 19 ``wield-light`` and the stop).

    python tests/extract_n1b_441_light_swap_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-441-204119")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-441-light-swap-1208.json.xz"
BOARDS = (122, 125, 126, 127, 128)
FIRST_DECISION_ROW = 157


def _rows(name):
    with gzip.open(ROOT / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    states = _rows("state.jsonl.gz")
    decisions = _rows("bot-decisions.jsonl.gz")[FIRST_DECISION_ROW:]
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "decisions": [[row["decision_sequence"], row["turn"], row["key"], row["reason"]]
                      for row in decisions],
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True).encode("ascii"),
                                      preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
