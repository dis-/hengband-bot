"""Extract tests/fixtures/n1a-overweight-home-1214/ (tests/test_n1a_overweight_home_1214.py).

Source: n1-a life-546 (Amberite Rogue Lv50, build bot-04840b922), the incident capture of
town:blocked:overweight-home-unreachable 2026-12-14 10:13:37 (turn 21036854), copied read-only to
``jsonlog/incidents-n1a-overweight-101344``.  The capture has no town-arrival checkpoint.  Kept:

- ``boards``: state.jsonl.gz rows 29 (turn 21036851, the board of the destruction ``01ke`` of the
  unsellable Lv3 歌集[リヴェンデルの竪琴], 222.5 lb) and 31 (turn 21036854, the board of the stop,
  219.5 lb);
- ``decisions``: (sequence, turn, key, reason) of bot-decisions.jsonl.gz;
- ``waivers``: bot-stdout.log's ``<overweight-departure-waived>`` lines of the visit (the last one,
  220.5 lb allowed 221.9 lb, is the visit's waiver the stop board's load is within).

    python tests/extract_n1a_overweight_home_1214_fixture.py [<capture directory>]
"""
import gzip
import json
import lzma
import re
import sys
from pathlib import Path

CAPTURE = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-overweight-101344"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-overweight-home-1214"
BOARDS = (29, 31)
WAIVED = re.compile(r"<overweight-departure-waived> cause=(\S+) weight=(\d+) limit=(\d+) "
                    r"allowed=(\d+) forced=(\w+)")


def _rows(path):
    with gzip.open(path, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main():
    capture = Path(sys.argv[1]) if len(sys.argv) > 1 else CAPTURE
    states = _rows(capture / "state.jsonl.gz")
    decisions = [[row["decision_sequence"], row["turn"], row["key"], row["reason"]]
                 for row in _rows(capture / "bot-decisions.jsonl.gz") if "reason" in row]
    waivers = [dict(cause=m[1], weight=int(m[2]), limit=int(m[3]), allowed=int(m[4]),
                    forced=m[5] == "True")
               for m in WAIVED.finditer((capture / "bot-stdout.log").read_text(
                   encoding="utf-8", errors="replace"))]
    data = {"boards": {str(index): states[index] for index in BOARDS},
            "decisions": decisions, "waivers": waivers}
    FIXTURE.mkdir(parents=True, exist_ok=True)
    (FIXTURE / "capture.json.xz").write_bytes(lzma.compress(
        json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=9))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
