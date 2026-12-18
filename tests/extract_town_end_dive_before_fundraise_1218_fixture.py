"""Extract tests/fixtures/town-end-dive-before-fundraise-1218/ (tests/test_town_end_dive_before_fundraise_1218_recorded.py).

Source (a stop capture copied read-only from the viewing server): n1-a life-550 (Amberite Chaos
Warrior Lv47, 163,497 gold, build bot-56907914e), ``C:/hengband-backups/state-logs/
n1a-550-equipment-home-exhausted-20261218/capture-1311.tar``, its ``state.jsonl.gz``, the last line
only: the town board of town:blocked:depth-gate:destination-90:missing-resist_shard (2026-12-18 13:11:49).

Kept: that response line (``stop.json.xz``).

    python tests/extract_town_end_dive_before_fundraise_1218_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1a-550-equipment-home-exhausted-20261218/capture-1311.tar")
TARGET = Path(__file__).with_name("fixtures") / "town-end-dive-before-fundraise-1218"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    with tarfile.open(CAPTURE) as archive:
        member = next(name for name in archive.getnames() if name.endswith("/state.jsonl.gz"))
        data = archive.extractfile(member).read()
    lines = [line for line in gzip.GzipFile(fileobj=io.BytesIO(data)).read().decode("utf-8").splitlines()
             if line.strip()]
    row = json.loads(lines[-1])
    path = TARGET / "stop.json.xz"
    path.write_bytes(lzma.compress(json.dumps(row, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(member, len(lines), path.stat().st_size)


if __name__ == "__main__":
    main()
