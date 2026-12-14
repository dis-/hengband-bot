"""Extract tests/fixtures/n1d-011-stair-pocket-1215/ (tests/test_n1d_011_stair_pocket_1215_recorded.py).

Source: n1-d life-011 (Zombie Magic-Eater Lv41, build bot-0bc441724), the viewing server's stop
capture of 2026-12-15 02:59:42 (``loop-detected``, Angband 48F), copied read-only to the
coordinator's scratch directory ``stops-1215/20261215-025942-loop-detected`` (bot-decisions.jsonl.gz,
state.jsonl.gz, policy-state.json.gz).

Kept:

* ``boards.json.xz``: the state.jsonl board of each turn in ``TURNS`` (the first ``player_turn``
  line of the turn): the 48F arrival (3015141), the flash board (3015147), the first
  ``stuck:wander`` (3015154), the first wander after the circle's map (3015190) and the last wander
  before the Teleportation (3015423).
* ``live-decisions.json.xz``: every decision of the capture as (sequence, turn, reason, key, y, x).
* ``absorbed.json.xz``: the checkpoint's absorption record (``_me_staff_sequence.absorbed``) and its
  descent deferral (``_descent_blocked``, ``_descent_block_countdown``).

    python tests/extract_n1d_011_stair_pocket_1215_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-011-stair-pocket-1215"
TURNS = (3015141, 3015147, 3015154, 3015190, 3015423)
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _write(name, data):
    (FIXTURE / name).write_bytes(lzma.compress(
        json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=PRESET))


def main():
    capture = Path(sys.argv[1])
    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards = {}
    for raw in _lines(capture / "state.jsonl.gz"):
        if raw.get("type") == "player_turn" and raw["turn"] in TURNS and raw["turn"] not in boards:
            boards[raw["turn"]] = raw
    _write("boards.json.xz", [boards[turn] for turn in TURNS])
    _write("live-decisions.json.xz", [
        [row["decision_sequence"], row["turn"], row["reason"], row["key"],
         row["position"]["y"], row["position"]["x"]]
        for row in _lines(capture / "bot-decisions.jsonl.gz")])
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    _write("absorbed.json.xz", {
        "absorbed": state["_me_staff_sequence"]["absorbed"],
        "descent_blocked": state["_descent_blocked"],
        "descent_block_countdown": state["_descent_block_countdown"]})
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
