"""Extract tests/fixtures/deep-t1-rungs3-1201/ (tests/test_deep_t1_rungs3_1201_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater Lv38, HP 607, Angband 81F), stopped by the owner-halt
``loop-detected`` at 2026-12-01 08:13:20 (turn 8702986), read-only copies in
C:/hengband-backups/pdca/captures/deep-t1-rungs3-1201/ (copied from the viewing server's
~/hengbot-soak/n1-b/life-424/):

  jsonlog/snapshots/snapshots-current.jsonl.gz   the live snapshot log
  decisions-slim.jsonl.gz                         the bot-decisions rows of the floor (turn, reason,
                                                  key), cut on the server
  incident-captures/20261201-081318-loop-detected/town-arrival/policy.pkl
                                                  the town-arrival checkpoint before the floor
                                                  (turn 8650912): its absorbed-power lists

Kept: the player-turn boards of the 81F floor from its arrival (8700531) to the stop board
(7612189), their live (turn, reason, key) and the lists.

    python tests/extract_deep_t1_rungs3_1201_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-t1-rungs3-1201")
SNAPSHOTS = ROOT / "jsonlog/snapshots/snapshots-current.jsonl.gz"
DECISIONS = ROOT / "decisions-slim.jsonl.gz"
CHECKPOINT = ROOT / "incident-captures/20261201-081318-loop-detected/town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "deep-t1-rungs3-1201"
FIRST, LAST = 8700531, 8702986


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy

    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    with gzip.open(SNAPSHOTS, "rt", encoding="utf-8") as source:
        for line in source:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-81f.jsonl.xz", "\n".join(boards) + "\n")
    decided = {}
    with gzip.open(DECISIONS, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["reason"] != "loop-detected":
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    restored = restore_checkpoint_bytes(HengbotPolicy, CHECKPOINT.read_bytes())
    lists = {kind: [turn, [dict(row) for row in rows]]
             for kind, (turn, rows) in restored._me_device_lists.items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
