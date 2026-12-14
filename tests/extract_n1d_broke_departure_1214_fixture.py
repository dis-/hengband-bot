"""Extract tests/fixtures/n1d-broke-departure-1214/ (tests/test_n1d_broke_departure_1214.py).

Source: n1-d life-010 (Zombie Magic-Eater Lv34, build bot-37d42c1b4), the viewing server's stop
capture of 2026-12-14 14:03:04 (town:blocked:survival:recall_departure_ready, owner-halt), copied
read-only to the coordinator's scratchpad ``n1d-broke-140304/``.  The process restarted at
14:02:52 (decision 0, turn 5055182); ``state.jsonl.gz`` holds every response line since then (43:
boards, the skill and Magic-Eater lists, the Home list, the character dump) and
``bot-decisions.jsonl.gz`` the 32 decisions (0-31) the process made on them.

Kept: every response line (``responses.json.xz``), the decisions' key and reason
(``decisions.json.xz``) and the Magic-Eater staff record of the capture's policy checkpoint
(``staff-record.json.xz``: the absorbed counts and the stage; the restarted process read its own
from the runtime files, which the capture does not hold), with the stdout's last three lines.

    python tests/extract_n1d_broke_departure_1214_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-broke-departure-1214"
RESTART = "2026-12-14T14:02:52"
PRESET = 9 | lzma.PRESET_EXTREME


def _lines(path: Path) -> list[str]:
    return [line for line in gzip.decompress(path.read_bytes()).decode("utf-8").splitlines()
            if line.strip()]


def main():
    capture = Path(sys.argv[1])
    responses = [json.loads(line) for line in _lines(capture / "state.jsonl.gz")]
    decisions = [{"sequence": row["decision_sequence"], "turn": row["turn"], "key": row["key"],
                  "reason": row["reason"]}
                 for row in map(json.loads, _lines(capture / "bot-decisions.jsonl.gz"))
                 if row.get("time", "") >= RESTART and "objective" in row]
    state = json.loads(gzip.decompress((capture / "policy-state.json.gz").read_bytes()))
    record = state.get("state", state)["_me_staff_sequence"]
    staff = {"absorbed": record["absorbed"], "stage": record["stage"],
             "stdout_tail": (capture / "bot-stdout.log").read_text(encoding="utf-8").splitlines()[-3:]}
    FIXTURE.mkdir(parents=True, exist_ok=True)
    for name, data in (("responses.json.xz", responses), ("decisions.json.xz", decisions),
                       ("staff-record.json.xz", staff)):
        (FIXTURE / name).write_bytes(lzma.compress(
            json.dumps(data, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    print(len(responses), len(decisions),
          sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
