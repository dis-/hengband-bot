"""Build tests/fixtures/finale-death-n1d-028-1229.jsonl.gz (n1-d life-028's last Angband 100F boards,
2026-12-29 03:20:50-03:20:53, turns 5806616-5806698).

Source, on the soak server (~/hengbot-soak/n1-d/life-028): the last rows of state.jsonl, and
captures/20261229-032055-exit-no-marker/bot-decisions.jsonl.gz and policy-state.json.gz.  The first
row (type ``policy_state``) carries the Magic-Eater's device lists and absorption record as saved at
the death and the live [turn, reason, key] of these boards; each board names the fields equal to the
previous board's in ``_same`` (tests/support/finale_416 ``boards``).

Usage: python tests/extract_n1d_028_finale_death_1229_fixture.py <state.jsonl.gz>
       <bot-decisions.jsonl.gz> <policy-state.json.gz>
"""
import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).with_name("fixtures") / "finale-death-n1d-028-1229.jsonl.gz"
FIRST_TURN = 5806616


def rows_of(path: str) -> list:
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def main(state: str, decisions: str, policy_state: str) -> None:
    boards = [row for row in rows_of(state)
              if row.get("type") == "player_turn" and row["turn"] >= FIRST_TURN]
    with gzip.open(policy_state, "rt", encoding="utf-8") as stream:
        saved = json.load(stream)["state"]
    header = {"type": "policy_state", "_me_device_lists": saved["_me_device_lists"],
              "absorbed": saved["_me_staff_sequence"]["absorbed"],
              "decisions": [[row["turn"], row["reason"], row["key"]] for row in rows_of(decisions)
                            if row["turn"] >= FIRST_TURN]}
    previous = {}
    with gzip.open(OUT, "wt", encoding="utf-8") as stream:
        stream.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")) + "\n")
        for row in boards:
            same = [key for key in row if key not in ("type", "turn")
                    and key in previous and previous[key] == row[key]]
            written = {key: value for key, value in row.items() if key not in same}
            if same:
                written["_same"] = same
            stream.write(json.dumps(written, ensure_ascii=False, separators=(",", ":")) + "\n")
            previous = row
    print(len(boards), boards[0]["turn"], boards[-1]["turn"])


if __name__ == "__main__":
    main(*sys.argv[1:])
