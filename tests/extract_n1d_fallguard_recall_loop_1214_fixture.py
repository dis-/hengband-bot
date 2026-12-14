"""Extract tests/fixtures/n1d-fallguard-recall-loop-1214/
(tests/test_n1d_fallguard_recall_loop_1214.py).

Source: n1-d life-010 (Zombie Magic-Eater Lv34, build bot-04840b922), the viewing server's stop
capture of 2026-12-14 07:26:12 (``town:blocked:survival:recall_departure_ready``), copied read-only
to the coordinator's scratch directory ``n1d-fallguard-072618`` (bot-decisions.jsonl.gz,
state.jsonl.gz, policy-state.json.gz).

Kept:

* ``boards.json.xz``: the state.jsonl board of each turn in ``TURNS`` (the first ``player_turn``
  line of the turn): the town board the last ``town:repetition-depart:recall`` was read on, the
  Angband 49F arrival board its Recall landed on (``deep-fall-guard:recall``), and the town board of
  the earlier ``town:recall-to-angband`` read.
* ``live-decisions.json.xz``: every decision of the capture as (sequence, turn, reason, key).
* ``absorbed.json.xz``: the checkpoint's absorption record (``_me_staff_sequence.absorbed``) and
  the inputs the staff list was last shown under (``_me_device_list_boards.staff``).

    python tests/extract_n1d_fallguard_recall_loop_1214_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-fallguard-recall-loop-1214"
TURNS = (5051540, 5054354, 5054511)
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
        [row["decision_sequence"], row["turn"], row["reason"], row["key"]]
        for row in _lines(capture / "bot-decisions.jsonl.gz")])
    with gzip.open(capture / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        state = json.load(stream)["state"]
    _write("absorbed.json.xz", {
        "absorbed": state["_me_staff_sequence"]["absorbed"],
        "staff_list_board": state["_me_device_list_boards"]["staff"]})
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
