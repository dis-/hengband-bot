"""Extract tests/fixtures/n1a-550-depth-abilities-1219/ (tests/test_n1a_550_depth_abilities_1219_recorded.py).

Source (a stop capture copied read-only from the viewing server): n1-a life-550 (Amberite Chaos
Warrior Lv46, 19,344 gold, build bot-4d5ffe6e4), ``C:/hengband-backups/state-logs/
n1a-550-depth-abilities-20261219/n1a550b.tgz``, its ``state.jsonl.gz``: the stop board (2026-12-19
18:55:00, turn 11372833, decision 51315, ``town:blocked:survival:depth_abilities``).

Kept: that response line (``stop.json.xz``).

    python tests/extract_n1a_550_depth_abilities_1219_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1a-550-depth-abilities-20261219/n1a550b.tgz")
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-depth-abilities-1219"
PRESET = 9 | lzma.PRESET_EXTREME
TURNS = {"stop.json.xz": 11372833}


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    with tarfile.open(CAPTURE) as archive:
        member = next(name for name in archive.getnames() if name.endswith("/state.jsonl.gz"))
        data = archive.extractfile(member).read()
    rows = [json.loads(line) for line in
            gzip.GzipFile(fileobj=io.BytesIO(data)).read().decode("utf-8").splitlines() if line.strip()]
    for name, turn in TURNS.items():
        # The last town board of that turn (the board the decision was made on).
        row = [row for row in rows if row.get("turn") == turn
               and (row.get("floor") or {}).get("dungeon_id") == 0][-1]
        path = TARGET / name
        path.write_bytes(lzma.compress(json.dumps(row, ensure_ascii=False).encode("utf-8"), preset=PRESET))
        print(name, turn, path.stat().st_size)


if __name__ == "__main__":
    main()
