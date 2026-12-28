"""Cut the fixture of tests/test_n1a_550_hold_any_1228_recorded.py.

Source: the stationary:exhausted:angband-finale:hold capture of n1-a life-550, Angband 99F
2026-12-28 18:17:57 (captures/20261228-181757-...): the first ``BOARDS`` player boards of
``state.jsonl.gz`` as they are, of ``bot-decisions.jsonl.gz`` the fields the test reads, and of
``policy-state.json.gz`` the floor the policy remembered (``terrain.floor_t``).
Run: python tests/extract_n1a_550_hold_any_1228_fixture.py <capture dir>
"""
import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "n1a-550-hold-any-1228"
BOARDS = 24
FIELDS = ("decision_sequence", "turn", "reason", "key", "position", "visible_hostiles")
BATTLE = ("phase", "last_seen", "stand", "stand_given_up", "hurt_holds", "melt_charges")


def written(name: str, lines) -> None:
    with gzip.GzipFile(OUT / name, "wb", mtime=0) as out:
        for line in lines:
            out.write(line.encode("utf-8"))


def main(source: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with gzip.open(source / "state.jsonl.gz", "rt", encoding="utf-8", newline="") as stream:
        written("state.jsonl.gz", [line for line in stream if line.strip()][:BOARDS])
    cuts = []
    with gzip.open(source / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            cut = {name: row.get(name) for name in FIELDS}
            held = (row.get("angband_finale") or {}).get("battle") or {}
            cut["battle"] = {name: held.get(name) for name in BATTLE}
            cuts.append(json.dumps(cut, ensure_ascii=False) + "\n")
    written("decisions.jsonl.gz", cuts)
    with gzip.open(source / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        floor = sorted(json.load(stream)["terrain"]["floor_t"])
    written("remembered_floor.json.gz", [json.dumps(floor)])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
