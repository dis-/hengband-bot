"""Extract the fixture of n1-e life-003's interrupted wait for the Rod of Detection on Angband 85F
(2026-12-06 15:30:52, stall:deep-detection-rod:wait-recharge, zombie Magic-Eater CL47).

* tests/fixtures/n1e-003-rod-wait-interrupted-1207.jsonl.gz: the player_turn boards (the last board
  of a turn) of the incident capture's state.jsonl.gz, turns 4253634-4253844, 83 boards; a row
  lists in ``_same`` the fields equal to the previous row's and leaves them out
  (tests/support/finale_416.boards expands them).  Every one of them was decided
  ``deep-detection-rod:wait-recharge`` ``R10`` on (39,83) (the capture's bot-decisions.jsonl.gz).
  Source: jsonlog/incidents-n1e-003-153052/20261206-153052-stall-deep-detection-rod-wait-recharge/.

    python tests/extract_n1e_003_rod_wait_interrupted_1207_fixture.py <state.jsonl.gz>
"""
import gzip
import json
import sys
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "n1e-003-rod-wait-interrupted-1207.jsonl.gz"


def boards(source: Path) -> None:
    kept = {}
    with gzip.open(source, "rt", encoding="utf-8") as stream:
        for line in stream:
            raw = json.loads(line)
            if raw.get("type") == "player_turn":
                kept[raw["turn"]] = raw  # the last board of a turn is the decision's
    previous = None
    with gzip.GzipFile(FIXTURE, "wb", mtime=0) as out:
        for turn in sorted(kept):
            raw = kept[turn]
            row = dict(raw)
            if previous is not None:
                same = sorted(key for key in raw if key in previous and previous[key] == raw[key]
                              and key not in ("turn", "type"))
                for key in same:
                    del row[key]
                if same:
                    row["_same"] = same
            previous = raw
            out.write((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    print(FIXTURE, FIXTURE.stat().st_size, len(kept))


if __name__ == "__main__":
    boards(Path(sys.argv[1]))
