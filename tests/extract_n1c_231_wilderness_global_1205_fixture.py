r"""Extract tests/fixtures/n1c-231-wilderness-global-1205.json.gz.

Source: n1-c life-231's loop-detected stop of 2026-12-05 07:59:21 (Zombie Magic-Eater Lv47, turn
4186960, build bot-5cb8dbfd4), copied read-only from the viewing server's
incident-captures/20261205-075921-loop-detected/ and jsonlog/last-decisions.jsonl to
C:\hengband-backups\pdca\captures\n1c-231-wilderness-global-1205\.  Kept, unchanged: the boards
from the Recall's arrival on the wilderness (turn 4184793) to the second refused '<' (turn 4186821,
「襲撃から逃げるにはマップの端まで移動しなければならない。 <x2>」), the green dragon's boards
around the melee of turn 4186876 through the refusal of turn 4186880, and the decision-log rows
of the surface through the stop.

    python tests/extract_n1c_231_wilderness_global_1205_fixture.py [capture directory]
"""
import gzip
import json
import sys
from pathlib import Path

SOURCE = Path(r"C:\hengband-backups\pdca\captures\n1c-231-wilderness-global-1205")
TARGET = Path(__file__).with_name("fixtures") / "n1c-231-wilderness-global-1205.json.gz"
FIRST_TURN = 4184793
SECOND_REFUSAL_TURN = 4186821
DRAGON_TURNS = (4186872, 4186880)


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    capture = next((source / "incident-captures").glob("20261205-075921-*"))
    with gzip.open(capture / "snapshots" / "snapshots-current.jsonl.gz", "rt", encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    boards = []
    for row in rows:
        if row["turn"] < FIRST_TURN:
            continue
        boards.append(row)
        if row["turn"] == SECOND_REFUSAL_TURN and row["messages"]:
            break
    dragon = [row for row in rows if DRAGON_TURNS[0] <= row["turn"] <= DRAGON_TURNS[1]]
    decisions = [json.loads(line) for line in
                 (source / "jsonlog" / "last-decisions.jsonl").read_text(encoding="utf-8").splitlines()]
    decisions = [row for row in decisions if row["t"] >= FIRST_TURN and row["f"] == [0, 0, 0]]
    with gzip.open(TARGET, "wt", encoding="utf-8") as stream:
        json.dump({"boards": boards, "dragon": dragon, "decisions": decisions}, stream, ensure_ascii=False)
    print(len(boards), len(dragon), len(decisions), TARGET.stat().st_size)


if __name__ == "__main__":
    main()
