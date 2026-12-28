"""Cut the fixture of tests/test_n1a_550_hold_unseen_1228_recorded.py.

Source: the stationary:exhausted:angband-finale:hold capture of n1-a life-550, Angband 99F
2026-12-28 10:58:51 (captures/20261228-105851-...): ``state.jsonl.gz`` whole, and of
``bot-decisions.jsonl.gz`` the fields the test reads.
Run: python tests/extract_n1a_550_hold_unseen_1228_fixture.py <capture dir>
"""
import gzip
import json
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-hold-unseen-1228"
FIELDS = ("decision_sequence", "turn", "reason", "key", "position", "visible_hostiles")
BATTLE = ("phase", "last_seen", "stand", "dropped", "hurt_holds", "melt_charges")


def main(source: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / "state.jsonl.gz", OUT / "state.jsonl.gz")
    with gzip.open(source / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream, \
            gzip.GzipFile(OUT / "decisions.jsonl.gz", "wb", mtime=0) as out:
        for row in map(json.loads, stream):
            cut = {name: row.get(name) for name in FIELDS}
            held = (row.get("angband_finale") or {}).get("battle") or {}
            cut["battle"] = {name: held.get(name) for name in BATTLE}
            out.write((json.dumps(cut, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
