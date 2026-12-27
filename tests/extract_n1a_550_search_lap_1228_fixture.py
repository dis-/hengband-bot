"""Cut the fixture of tests/test_n1a_550_search_lap_1228_recorded.py.

Source: the loop-detected capture of n1-a life-550, Angband 99F 2026-12-28 07:19:30
(captures/20261228-071930-loop-detected): ``state.jsonl.gz`` whole, and of ``bot-decisions.jsonl.gz``
the fields the test reads.
Run: python tests/extract_n1a_550_search_lap_1228_fixture.py <capture dir>
"""
import gzip
import json
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-search-lap-1228"
FIELDS = ("decision_sequence", "turn", "reason", "key", "position", "pingpong")


def main(source: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / "state.jsonl.gz", OUT / "state.jsonl.gz")
    with gzip.open(source / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream, \
            gzip.GzipFile(OUT / "decisions.jsonl.gz", "wb", mtime=0) as out:
        for row in map(json.loads, stream):
            cut = {name: row.get(name) for name in FIELDS}
            out.write((json.dumps(cut, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
