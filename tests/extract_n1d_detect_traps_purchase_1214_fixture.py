"""Extract tests/fixtures/n1d-detect-traps-purchase-1214/
(tests/test_n1d_detect_traps_purchase_1214.py).

Source: n1-d life-010 (Zombie Magic-Eater Lv34, build bot-04840b922), the viewing server's stop
capture of 2026-12-14 14:03:04, copied read-only to the coordinator's scratch directory
``n1d-broke-140304`` (state.jsonl.gz).

Kept:

* ``alchemist.json.xz``: the first ``store`` board of the capture standing in the Alchemist
  (store_type 4), whose page shelves the Scrolls of Detect Traps (トラップ感知の巻物, tval 70,
  sval 28).

    python tests/extract_n1d_detect_traps_purchase_1214_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-detect-traps-purchase-1214"
ALCHEMIST = 4
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _write(name, data):
    (FIXTURE / name).write_bytes(lzma.compress(
        json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=PRESET))


def main():
    capture = Path(sys.argv[1])
    FIXTURE.mkdir(parents=True, exist_ok=True)
    board = next(raw for raw in _lines(capture / "state.jsonl.gz")
                 if raw.get("type") == "store"
                 and (raw.get("store") or {}).get("store_type") == ALCHEMIST)
    _write("alchemist.json.xz", board)
    print(board["turn"], board["player"]["gold"],
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
