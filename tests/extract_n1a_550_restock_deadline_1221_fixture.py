"""Extract tests/fixtures/n1a-550-restock-deadline-1221.json.xz (tests/test_n1a_550_restock_deadline_1221_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv49, build bot-240922dd1), the capture of the owner
halt on town:blocked:stage-deadline:buy at 2026-12-21 00:35:43,
C:/hengband-backups/state-logs/n1a-550-stage-deadline-buy-20261221/n1a550d.tgz, extracted into an
empty directory: ``captures/20261221-003549-town-blocked-stage-deadline-buy/``.

Kept: the last 17 boards of ``state.jsonl`` (the board of each town:wait-restock:magic ``R300``
from decision 3920 and the stop's board, 3936) and the decision rows of the same sequence numbers
(time, turn, reason, key).

    python tests/extract_n1a_550_restock_deadline_1221_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-restock-deadline-1221.json.xz"
FIRST_SEQUENCE = 3920
ROWS = 17


def main(capture: Path):
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [json.loads(line) for line in stream][-ROWS:]
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    decisions = [{name: row.get(name) for name in ("time", "decision_sequence", "turn", "reason", "key")}
                 for row in rows[-ROWS:]]
    assert decisions[0]["decision_sequence"] == FIRST_SEQUENCE, decisions[0]
    assert [board["turn"] for board in boards] == [row["turn"] for row in decisions]
    with lzma.open(FIXTURE, "wt", encoding="utf-8") as stream:
        json.dump({"boards": boards, "decisions": decisions}, stream, ensure_ascii=False)
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
