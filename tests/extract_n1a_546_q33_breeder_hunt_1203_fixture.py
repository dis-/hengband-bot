"""Extract tests/fixtures/n1a-546-q33-breeder-hunt-1203/.

Source (copied read-only from the viewing server to
C:/hengband-backups/pdca/captures/q33-reward-value-1203/n1a-546/): n1-a life-546's town-arrival
checkpoint of 2026-12-01 03:38:54 (the halted state the 05:50 restart continued from: Rogue Lv47,
heavy crossbow, no bolts by the time of the hold), and the first Quest 33 boards of the snapshot log
snapshots-20261201-055734-9f9e92.jsonl.gz (``player_turn`` boards on the quest floor, in order) up to
board ``LAST``: the one 冥界イモムシの大群 (race 213) seen five cells away at board 152 (turn 9761764).

    PYTHONPATH="src;tests" python tests/extract_n1a_546_q33_breeder_hunt_1203_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

CAPTURE = Path("C:/hengband-backups/pdca/captures/q33-reward-value-1203/n1a-546")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-q33-breeder-hunt-1203"
LAST = 156


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    policy = (CAPTURE / "town-arrival-0338" / "policy.pkl").read_bytes()
    (TARGET / "policy.pkl.xz").write_bytes(lzma.compress(policy))
    boards = []
    with gzip.open(CAPTURE / "snapshots-20261201-055734-9f9e92.jsonl.gz", "rt", encoding="utf-8",
                   errors="surrogateescape") as lines:
        for line in lines:
            try:
                raw = json.loads(line)
            except ValueError:
                continue
            if raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == 33:
                boards.append(raw)
                if len(boards) > LAST:
                    break
    (TARGET / "boards.json.xz").write_bytes(lzma.compress(
        json.dumps(boards, ensure_ascii=False).encode("utf-8", "surrogateescape")))
    print(len(boards), sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
