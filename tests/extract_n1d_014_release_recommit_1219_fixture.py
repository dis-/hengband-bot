"""Extract tests/fixtures/n1d-014-release-recommit-1219/ (tests/test_n1d_014_release_recommit_1219_recorded.py).

Source (a stop capture copied read-only from the viewing server): n1-d life-014 (Zombie Magic-Eater
Lv36, build bot-c20118f8a, the process resumed 2026-12-19 19:15:50),
``C:/hengband-backups/state-logs/n1d-014-departure-unsat-20261219/n1d014b.tgz``: its
``state.jsonl.gz`` lines 0 (the process's first board), 8 (the Alchemist's page), 12 (the
Temple's page), 21 (the commit board, turn 2616465), 27 (HP 690/701, turn 2616485), 32 (Home's
page after the deposit, turn 2616826) and 36 (the stop board, turn 2616841, 19:15:58
town:blocked:departure-unsatisfiable), and ``policy-state.json.gz``'s
``_me_staff_sequence.absorbed`` (the checkpoint the run left at 17:06:07, the last before the
restart).

    python tests/extract_n1d_014_release_recommit_1219_fixture.py
"""
import gzip
import io
import json
import lzma
import tarfile
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/state-logs/n1d-014-departure-unsat-20261219/n1d014b.tgz")
TARGET = Path(__file__).with_name("fixtures") / "n1d-014-release-recommit-1219"
PRESET = 9 | lzma.PRESET_EXTREME
LINES = {"first": 0, "alchemist": 8, "temple": 12, "commit": 21, "hurt": 27, "home": 32, "stop": 36}


def _member(archive, suffix):
    name = next(name for name in archive.getnames() if name.endswith(suffix))
    return gzip.GzipFile(fileobj=io.BytesIO(archive.extractfile(name).read())).read().decode("utf-8")


def _find(node, key):
    """The first value under ``key`` anywhere in the checkpoint's nested objects."""
    if isinstance(node, dict):
        if key in node:
            return node[key]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _find(child, key)
            if found is not None:
                return found
    return None


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    with tarfile.open(CAPTURE) as archive:
        lines = [line for line in _member(archive, "/state.jsonl.gz").splitlines() if line.strip()]
        state = json.loads(_member(archive, "/policy-state.json.gz"))
    rows = {name: json.loads(lines[index]) for name, index in LINES.items()}
    rows["absorbed"] = _find(state, "_me_staff_sequence")["absorbed"]
    for name, row in rows.items():
        path = TARGET / f"{name}.json.xz"
        path.write_bytes(lzma.compress(json.dumps(row, ensure_ascii=False).encode("utf-8"), preset=PRESET))
        print(name, path.stat().st_size)


if __name__ == "__main__":
    main()
