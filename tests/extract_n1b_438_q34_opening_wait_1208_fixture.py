"""Extract tests/fixtures/n1b-438-q34-opening-wait-1208.json.xz (tests/test_n1b_438_q34_opening_wait_1208_recorded.py).

Source: n1-b life-438 (Mindflayer Magic-Eater CL1, template BOT_PLAY.bot_mindflayer-20261207-fixed, build
bot-fd23481c9), the incident capture C:/hengband/bot-client/jsonlog/incidents-n1b-438-175336 of its first
``town:blocked:stage-deadline:quest`` (2026-12-08 17:53:36): ``state.jsonl.gz`` (every board of the life) and
``bot-decisions.jsonl.gz`` (every decision).

Kept: the state rows up to the first board after the opening's purchases (turn 175, row 24) and the
decisions that drained them (the session-start row dropped), with ``ENDS``: the end (exclusive) of the
state rows each decision drained, read from the recorded order (a ``~f``/``~9``/``C`` response row goes
with the decision after the key that asked for it).

    python tests/extract_n1b_438_q34_opening_wait_1208_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband/bot-client/jsonlog/incidents-n1b-438-175336")
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-438-q34-opening-wait-1208.json.xz"
ENDS = [1, 3, 4, 5, 6, 8, 9, 11, 12, 13, 15, 17, 18, 20, 21, 22, 23, 24, 25]
DECISION_FIELDS = ("decision_sequence", "turn", "reason", "key")


def main():
    lines = gzip.decompress((SOURCE / "state.jsonl.gz").read_bytes()).decode("utf-8").splitlines()
    decisions = [json.loads(line) for line in gzip.decompress(
        (SOURCE / "bot-decisions.jsonl.gz").read_bytes()).decode("utf-8").splitlines() if line.strip()]
    decisions = [{field: row[field] for field in DECISION_FIELDS}
                 for row in decisions if row.get("kind") != "session-start"][:len(ENDS)]
    case = {"lines": lines[:ENDS[-1]], "decisions": decisions, "ends": ENDS}
    FIXTURE.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False).encode("utf-8"), preset=9))
    print(FIXTURE.name, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
