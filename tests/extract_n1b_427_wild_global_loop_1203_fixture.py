r"""Extract tests/fixtures/n1b-427-wild-global-loop-1203.json.gz.

Source: n1-b life-427's loop-detected stop of 2026-12-03 12:33:55 (Magic-Eater Lv42, turn
10635401, build bot-7f5381c42), copied read-only from the viewing server's
incident-captures/20261203-123355-loop-detected/ and jsonlog/last-decisions.jsonl to
C:\hengband-backups\pdca\captures\n1b-427-wild-global-loop-1203\.  Kept: the boards from the
Recall's arrival on the surface (turn 10633833) to the first refused '<' (turn 10635401, the
refusal 「その前に食事をとらないと。」), unchanged, and the decision-log rows of the same span
through the stop; and from the earlier generation the three Angband 76F boards around the
survival:eat of turn 10602005 (one Jerky eaten with Rations and Waybread in the pack).

    python tests/extract_n1b_427_wild_global_loop_1203_fixture.py [capture directory]
"""
import gzip
import json
import sys
from pathlib import Path

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1b-427-wild-global-loop-1203")
TARGET = Path(__file__).with_name("fixtures") / "n1b-427-wild-global-loop-1203.json.gz"
FIRST_TURN = 10633833
REFUSED_TURN = 10635401
DUNGEON_TURNS = (10602000, 10602005, 10602009)


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    capture = next((source / "incident-captures").glob("20261203-123355-*"))
    with gzip.open(capture / "snapshots" / "snapshots-current.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    boards = []
    for row in rows:
        if row["turn"] < FIRST_TURN:
            continue
        boards.append(row)
        if row["turn"] == REFUSED_TURN and any(
                message.startswith("その前に食事をとらないと") for message in row["messages"]):
            break
    with gzip.open(capture / "snapshots" / "snapshots-20261203-123057-5b1799.jsonl.gz", "rt",
                   encoding="utf-8") as stream:
        earlier = [json.loads(line) for line in stream if line.strip()]
    dungeon = []
    for turn in DUNGEON_TURNS:
        dungeon.append(next(row for row in earlier if row["turn"] == turn))
    decisions = [json.loads(line) for line in
                 (source / "jsonlog" / "last-decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    decisions = [row for row in decisions if row["t"] >= FIRST_TURN and row["f"] == [0, 0, 0]]
    with gzip.open(TARGET, "wt", encoding="utf-8") as stream:
        json.dump({"boards": boards, "decisions": decisions, "dungeon": dungeon}, stream, ensure_ascii=False)
    print(len(boards), len(decisions), TARGET.stat().st_size)


if __name__ == "__main__":
    main()
