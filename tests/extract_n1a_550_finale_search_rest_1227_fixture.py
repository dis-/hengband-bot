"""Cut the fixture of tests/test_n1a_550_finale_search_rest_1227_recorded.py.

Source: n1-a life-550, Angband 99F, 2026-12-27 20:18-20:19: the snapshot ring
(``snapshots-current.jsonl.gz``) and the decision log (``rows-2013-2017.jsonl.gz``, a cut of
bot-decisions.jsonl), both cut to the turns FIRST-LAST.
Run: python tests/extract_n1a_550_finale_search_rest_1227_fixture.py <ring> <decision rows>
"""
import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-finale-search-rest-1227"
FIRST, LAST = 25085784, 25087800
FIELDS = ("turn", "reason", "key", "position")


def rows(path):
    """The rows of ``path`` in the window (the ring holds blank lines and may end cut)."""
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        try:
            for line in stream:
                if line.strip():
                    row = json.loads(line)
                    if FIRST <= (row.get("turn") or 0) <= LAST:
                        yield row
        except EOFError:
            return


def write(name, found):
    with gzip.GzipFile(OUT / name, "wb", mtime=0) as out:
        for row in found:
            out.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))


def main(ring: str, decisions: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    write("state.jsonl.gz", rows(ring))
    write("decisions.jsonl.gz", ({name: row.get(name) for name in FIELDS} for row in rows(decisions)))


if __name__ == "__main__":
    main(*sys.argv[1:3])
