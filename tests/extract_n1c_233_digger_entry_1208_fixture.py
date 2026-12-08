"""Extract tests/fixtures/n1c-233-digger-entry-1208.json.xz (tests/test_n1c_233_digger_entry_1208_recorded.py).

Source: n1-c life-233 (Zombie Magic-Eater), the two incident captures of the same halt
town:blocked:repetition (read-only):

- ``jsonlog/incidents-n1c-233-170747`` (Lv14, bot-4121f48f9, 2026-12-08 17:07:41, turn 489099);
- ``jsonlog/incidents-n1c-233-172405`` (Lv17, bot-fd23481c9, 2026-12-08 17:24, turn 657601).

Neither capture has a town-arrival checkpoint.  Kept from the first:

- ``boards``: state.jsonl.gz rows by index: 110 the Home list (``~9``), 121 the Home page the
  second digger was queued on (decision 8414), 153 the last walk board (32, 149), 154 the Yeek cave
  entrance (31, 150) of the step-off, 155 the board of the halt;
- ``decisions``: (sequence, turn, key, reason, fundraising mode) of bot-decisions.jsonl.gz from the
  first digger queue (row 97) to the halt;
- ``stdout``: the bot-stdout.log lines from the Home settlement to the halt;
- ``staff_sequence``: the policy-state.json ``_me_staff_sequence`` record;
- ``second``: the same decision tuples and stdout lines of the second capture's visit tail.

    python tests/extract_n1c_233_digger_entry_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

JSONLOG = Path("C:/hengband/bot-client/jsonlog")
FIRST = JSONLOG / "incidents-n1c-233-170747"
SECOND = JSONLOG / "incidents-n1c-233-172405"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-233-digger-entry-1208.json.xz"
BOARDS = (110, 121, 153, 154, 155)
FIRST_ROW = 97
SECOND_ROW = 99
SETTLEMENT = "<observed-without-operation> store=7"


def _rows(root, name):
    with gzip.open(root / name, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _decisions(root, first):
    return [[row["decision_sequence"], row["turn"], row["key"], row["reason"],
             (row.get("fundraising") or {}).get("mode")]
            for row in _rows(root, "bot-decisions.jsonl.gz")[first:]]


def _stdout(root):
    lines = (root / "bot-stdout.log").read_text(encoding="utf-8").splitlines()
    start = max(index for index, line in enumerate(lines) if line.startswith(SETTLEMENT))
    return lines[start:]


def main():
    states = _rows(FIRST, "state.jsonl.gz")
    with gzip.open(FIRST / "policy-state.json.gz", "rt", encoding="utf-8") as stream:
        checkpoint = json.load(stream)
    data = {
        "boards": {str(index): states[index] for index in BOARDS},
        "decisions": _decisions(FIRST, FIRST_ROW),
        "stdout": _stdout(FIRST),
        "staff_sequence": checkpoint["state"]["_me_staff_sequence"],
        "second": {"decisions": _decisions(SECOND, SECOND_ROW), "stdout": _stdout(SECOND)},
    }
    FIXTURE.write_bytes(lzma.compress(json.dumps(data, sort_keys=True, ensure_ascii=False)
                                      .encode("utf-8"), preset=9 | lzma.PRESET_EXTREME))
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
