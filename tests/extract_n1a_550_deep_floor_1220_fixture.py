"""Extract tests/fixtures/n1a-550-deep-floor-1220/ (tests/test_deep_floor_capture_1220_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv49, build bot-835bd5cad), read-only copies in
C:/hengband-backups/pdca/:

  n1a-550-town-end-1220/jsonlog/town-arrival/20261220-151859.178300001-turn13032793/
      the town-arrival checkpoint of 15:18:59 and its 15 journal rows (the visit's shopping, the
      repetition departure's Recall read to Angband 90F, its countdown)
  n1a-550-90f-churn-1220/boards-trip1519.jsonl.gz
      the life's recorded boards (jsonlog/snapshots) of turns 13032780-13034890: the 90F floor of
      15:19:15-15:19:33 to its stuck:deep-recall read (decision 33866, turn 13034610), the countdown,
      and the first town board after it
  n1a-550-90f-churn-1220/bot-decisions-1516-1522.jsonl.gz
      the live decision log of the same turns (key, reason, decision sequence)

Kept: the checkpoint and its 15 rows (support.town_arrival_fixture ``extract``), and the
``player_turn`` boards after the last journalled turn (``boards.jsonl.xz``).

    python tests/extract_n1a_550_deep_floor_1220_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROOT = Path("C:/hengband-backups/pdca")
VISIT = ROOT / "n1a-550-town-end-1220/jsonlog/town-arrival/20261220-151859.178300001-turn13032793"
BOARDS = ROOT / "n1a-550-90f-churn-1220/boards-trip1519.jsonl.gz"
DECISIONS = ROOT / "n1a-550-90f-churn-1220/bot-decisions-1516-1522.jsonl.gz"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-deep-floor-1220"
ROWS = 15
# The last journalled board's turn (row 14, town:wait-recall).
LAST_TOWN_TURN = 13033070


def main():
    extract(VISIT, FIXTURE, ROWS)
    lines = []
    with gzip.open(BOARDS, "rt", encoding="utf-8") as stream:
        for line in stream:
            raw = json.loads(line)
            if raw.get("type") == "player_turn" and raw["turn"] > LAST_TOWN_TURN:
                lines.append(line if line.endswith("\n") else line + "\n")
    (FIXTURE / "boards.jsonl.xz").write_bytes(lzma.compress("".join(lines).encode("utf-8"),
                                                           preset=PRESET))
    turns = {json.loads(line)["turn"] for line in lines}
    recorded = []
    with gzip.open(DECISIONS, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("turn") in turns:
                recorded.append([row["turn"], row.get("key"), row.get("reason"), row["decision_sequence"]])
    (FIXTURE / "decisions.json.xz").write_bytes(lzma.compress(json.dumps(recorded).encode("utf-8"),
                                                               preset=PRESET))
    print(len(lines), len(recorded), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
