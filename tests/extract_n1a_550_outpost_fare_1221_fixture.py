"""Extract tests/fixtures/n1a-550-outpost-fare-1221.json.xz (tests/test_n1a_550_outpost_fare_1221_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50, finale preparation), the capture of the stop
on town:blocked:outpost-fare-no-sale at 2026-12-21 18:12:09,
C:/hengband-backups/state-logs/n1a-550-outpost-fare-20261221/n1a550fare.tgz, extracted into an
empty directory: ``life-550/captures/20261221-181209-town-blocked-outpost-fare-no-sale/``.

Kept: every board of ``state.jsonl`` (43, from the General Store of Angwil at 114 gold to the
stop's board) and the decision rows from the Zul trip's walk back to the stop (time, sequence,
turn, reason, key).

    python tests/extract_n1a_550_outpost_fare_1221_fixture.py <capture directory>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-outpost-fare-1221.json.xz"
FIRST_BOARD_TURN = 14840753
STOP = "town:blocked:outpost-fare-no-sale"


def main(capture: Path):
    with gzip.open(capture / "state.jsonl.gz", "rt", encoding="utf-8") as stream:
        boards = [json.loads(line) for line in stream]
    with gzip.open(capture / "bot-decisions.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    decisions = [{name: row.get(name) for name in ("time", "decision_sequence", "turn", "reason", "key")}
                 for row in rows]
    assert boards[0]["turn"] == FIRST_BOARD_TURN and boards[0]["player"]["gold"] == 114, boards[0]["turn"]
    assert decisions[-1]["reason"] == STOP and boards[-1]["turn"] == decisions[-1]["turn"]
    with lzma.open(FIXTURE, "wt", encoding="utf-8") as stream:
        json.dump({"boards": boards, "decisions": decisions}, stream, ensure_ascii=False)
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
