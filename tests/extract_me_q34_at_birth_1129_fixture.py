"""Extract tests/fixtures/me-q34-at-birth-1129.jsonl.xz (tests/test_me_q34_at_birth_1129_recorded.py).

Source: n1-b life-421 (Klackon Magic-Eater, born 2026-11-28 08:32, restarted 09:34) on hengband.net,
the first 149 rows of ``jsonlog/snapshots/snapshots-20261128-100000-072576.jsonl.gz`` copied read-only
to C:/hengband-backups/pdca/captures/n1b-421-quest-lantern-1128/n1b-421-birth-149.jsonl.

Kept: the player-turn boards of turn 1 (the birth, CL1 in the Outpost, 100 gold, the Wand of Magic
Missile carried) and turn 849 (after the opening's purchases: 20 torches, 1 gold).

    python tests/extract_me_q34_at_birth_1129_fixture.py
"""
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband-backups/pdca/captures/n1b-421-quest-lantern-1128/n1b-421-birth-149.jsonl")
FIXTURE = Path(__file__).with_name("fixtures") / "me-q34-at-birth-1129.jsonl.xz"
TURNS = (1, 849)


def main():
    kept = {}
    for line in SOURCE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("type") == "player_turn" and row["turn"] in TURNS:
            kept[row["turn"]] = row   # the last board of each turn
    text = "\n".join(json.dumps(kept[turn], ensure_ascii=False) for turn in TURNS) + "\n"
    FIXTURE.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))
    print(FIXTURE.name, FIXTURE.stat().st_size)


if __name__ == "__main__":
    main()
