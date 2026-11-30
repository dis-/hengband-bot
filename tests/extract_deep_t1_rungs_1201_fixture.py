"""Extract tests/fixtures/deep-t1-rungs-1201/ (tests/test_deep_t1_rungs_1201_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater Lv37, HP 514, Angband 77F), stopped by the owner-halt
``loop-detected`` at 2026-12-01 03:53:34 (turn 6800947), read-only copies in
C:/hengband-backups/pdca/captures/deep-t1-rungs-1201/ (copied from the viewing server's
~/hengbot-soak/n1-b/life-424/):

  jsonlog/snapshots/snapshots-current.jsonl.gz   the live snapshot log
  decisions-0330.jsonl.gz                         bot-decisions rows from 03:30 on
  incident-captures/20261201-035331-loop-detected/town-arrival/policy.pkl
                                                  the town-arrival checkpoint before the floor
                                                  (turn 6751182): its absorbed-power lists

Kept: the player-turn boards of the 77F floor from its arrival (6800481) to the stop board
(6800947), their live (turn, reason, key) and the lists.

    python tests/extract_deep_t1_rungs_1201_fixture.py
"""
import gzip
import json
import lzma
import pickle
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-t1-rungs-1201")
SNAPSHOTS = ROOT / "jsonlog/snapshots/snapshots-current.jsonl.gz"
DECISIONS = ROOT / "decisions-0330.jsonl.gz"
CHECKPOINT = ROOT / "incident-captures/20261201-035331-loop-detected/town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "deep-t1-rungs-1201"
FIRST, LAST = 6800481, 6800947


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy

    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    with gzip.open(SNAPSHOTS, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-77f.jsonl.xz", "\n".join(boards) + "\n")
    decided = {}
    with gzip.open(DECISIONS, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= (row.get("turn") or 0) <= LAST and row.get("reason") != "loop-detected":
                decided[row["turn"]] = (row["turn"], row.get("reason"), row.get("key"))
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    restored = restore_checkpoint_bytes(HengbotPolicy, CHECKPOINT.read_bytes())
    lists = {kind: [turn, [dict(row) for row in rows]]
             for kind, (turn, rows) in restored._me_device_lists.items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
