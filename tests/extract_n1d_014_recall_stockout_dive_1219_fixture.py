"""Extract tests/fixtures/n1d-014-recall-stockout-dive-1219/ (tests/test_n1d_014_recall_stockout_dive_1219_recorded.py).

Source (a stop capture copied read-only from the viewing server): n1-d life-014 (Zombie Magic-Eater
Lv36, 11,721 gold, build bot-4d5ffe6e4), ``C:/hengband-backups/state-logs/
n1d-014-departure-unsat-20261219/n1d014.tgz``, its ``state.jsonl.gz``: the stop board
(2026-12-19 17:06:16, turn 2615640, town:blocked:departure-unsatisfiable), the Alchemist's page
(turn 2614842, after the purchase) and the Temple's page (turn 2614959, its one Word of Recall) and Home's page after the deposit (turn 2614559).

Kept: those four response lines (``stop``, ``alchemist``, ``temple``, ``home`` ``.json.xz``).

    python tests/extract_n1d_014_recall_stockout_dive_1219_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1d-014-departure-unsat-20261219/n1d014.tgz")
TARGET = Path(__file__).with_name("fixtures") / "n1d-014-recall-stockout-dive-1219"
PRESET = 9 | lzma.PRESET_EXTREME
# name: (turn, store type or None); the last line of that turn and store.
PICKS = {"stop.json.xz": (2615640, None), "alchemist.json.xz": (2614842, 4),
         "home.json.xz": (2614559, 7),
         "temple.json.xz": (2614959, 3)}


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    with tarfile.open(CAPTURE) as archive:
        member = next(name for name in archive.getnames() if name.endswith("/state.jsonl.gz"))
        data = archive.extractfile(member).read()
    rows = [json.loads(line) for line in
            gzip.GzipFile(fileobj=io.BytesIO(data)).read().decode("utf-8").splitlines() if line.strip()]
    for name, (turn, store) in PICKS.items():
        row = [row for row in rows if row.get("turn") == turn
               and (row.get("store") or {}).get("store_type") == store][-1]
        path = TARGET / name
        path.write_bytes(lzma.compress(json.dumps(row, ensure_ascii=False).encode("utf-8"), preset=PRESET))
        print(name, turn, store, path.stat().st_size)


if __name__ == "__main__":
    main()
