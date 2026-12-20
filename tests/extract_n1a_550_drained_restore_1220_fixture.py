"""Extract tests/fixtures/n1a-550-guardian-unlock-1220/drained-home.json.xz
(tests/test_n1a_550_drained_restore_1220_recorded.py).

Source (copied read-only from the viewing server): the stop capture of n1-a life-550 at
2026-12-20 01:34:34 (town:blocked:repetition, Amberite Chaos Warrior drained Lv48 -> Lv44, build
bot-2efc0b0a6), C:/hengband-backups/state-logs/n1a-550-repetition-20261220/n1a550e.tgz: from its
``state.jsonl.gz`` the boards on the Home's page (a Restore Life Levels on the shelf, 20 of 23
pack slots used).

    python tests/extract_n1a_550_drained_restore_1220_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1a-550-repetition-20261220/n1a550e.tgz")
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-guardian-unlock-1220"
PRESET = 9 | lzma.PRESET_EXTREME
HOME_CAPACITY = 240


def main():
    with tarfile.open(CAPTURE) as archive:
        member = next(name for name in archive.getnames() if name.endswith("/state.jsonl.gz"))
        data = archive.extractfile(member).read()
    rows = [json.loads(line) for line in
            gzip.GzipFile(fileobj=io.BytesIO(data)).read().decode("utf-8").splitlines() if line.strip()]
    home = [row for row in rows
            if (row.get("store") or {}).get("capacity") == HOME_CAPACITY]
    path = TARGET / "drained-home.json.xz"
    path.write_bytes(lzma.compress(json.dumps(home, ensure_ascii=False).encode("utf-8"),
                                   preset=PRESET))
    print(path.name, len(home), path.stat().st_size)


if __name__ == "__main__":
    main()
