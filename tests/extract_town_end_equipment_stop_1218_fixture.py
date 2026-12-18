"""Extract tests/fixtures/town-end-equipment-stop-1218/ (tests/test_town_end_equipment_stop_1218_recorded.py).

Sources (stop captures copied read-only from the viewing server), n1-a life-550 (Amberite Chaos
Warrior Lv47, 126,601 gold), ``C:/hengband-backups/state-logs/n1a-550-equipment-home-exhausted-20261218/
capture.tar``, ``20261218-064753-town-blocked-equipment-work-home-route-exhausted/state.jsonl.gz``,
its last line only: the town board of town:blocked:equipment-work-home-route-exhausted
(2026-12-18 06:47:49) (``stop``); ``capture-0740-0944.tar``,
``20261218-094417-town-blocked-survival-depth-abilities/state.jsonl.gz``, its last line only: the town
board of town:blocked:survival:depth_abilities (09:44:13) (``survival``).

Kept: those response lines (``<case>.json.xz``).

    python tests/extract_town_end_equipment_stop_1218_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

ROOT = Path("C:/hengband-backups/state-logs/n1a-550-equipment-home-exhausted-20261218")
CASES = {
    "stop": ("capture.tar",
             "20261218-064753-town-blocked-equipment-work-home-route-exhausted/state.jsonl.gz"),
    "survival": ("capture-0740-0944.tar",
                 "20261218-094417-town-blocked-survival-depth-abilities/state.jsonl.gz"),
}
TARGET = Path(__file__).with_name("fixtures") / "town-end-equipment-stop-1218"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for case, (tar, member) in CASES.items():
        with tarfile.open(ROOT / tar) as archive:
            data = archive.extractfile(member).read()
        lines = [line for line in gzip.GzipFile(fileobj=io.BytesIO(data)).read().decode("utf-8").splitlines()
                 if line.strip()]
        row = json.loads(lines[-1])
        path = TARGET / f"{case}.json.xz"
        path.write_bytes(lzma.compress(json.dumps(row, ensure_ascii=False).encode("utf-8"), preset=PRESET))
        print(case, len(lines), path.stat().st_size)


if __name__ == "__main__":
    main()
