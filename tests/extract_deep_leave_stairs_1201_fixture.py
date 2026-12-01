"""Extract tests/fixtures/deep-leave-stairs-1201/ (tests/test_deep_leave_stairs_first_1201_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater Lv41, HP 649, Angband 83F), live on build bot-d01771cf6,
the 83F floor visit of 2026-12-01 13:11:00 - 13:15:17 (turns 11561333 - 11605777): 1223 decisions,
692 of them ``stuck:deep-walk`` under the deep_t1_verdict LEAVE, left by the up staircase at
(24,88).  Read-only copies in C:/hengband-backups/pdca/captures/deep-leave-walk-1201/ (copied from
the viewing server's ~/hengbot-soak/n1-b/life-424/):

  n1b-424-snapshots/snapshots-20261201-131826-c96ef0.jsonl.gz   the snapshot log 13:00 - 13:18
  rows-n1-b-life-424.jsonl.gz      the 50F+ bot-decisions rows, cut on the server by a one-off
                                   read (time, turn, floor, position, HP, reason, key, verdict,
                                   the remembered stairs)
  n1b-424-town-arrival-0815/policy.pkl
                                   the latest town-arrival checkpoint with the absorbed-power lists
                                   (incident-captures/20261201-081531-loop-detected, turn 8.65M)

Kept: the player-turn boards of the visit (one per decided turn), their live (turn, reason, key) and the
lists.

    python tests/extract_deep_leave_stairs_1201_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-leave-walk-1201")
SNAPSHOTS = ROOT / "n1b-424-snapshots/snapshots-20261201-131826-c96ef0.jsonl.gz"
DECISIONS = ROOT / "rows-n1-b-life-424.jsonl.gz"
CHECKPOINT = ROOT / "n1b-424-town-arrival-0815/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "deep-leave-stairs-1201"
FIRST, LAST = 11561333, 11605777


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy

    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with gzip.open(DECISIONS, "rt", encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST and row["f"] == [1, 83, 0]:
                decided[row["turn"]] = (row["turn"], row["r"], row["k"])
    boards, seen = [], set()
    with gzip.open(SNAPSHOTS, "rt", encoding="utf-8") as source:
        for line in source:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST and row["turn"] in decided and row["turn"] not in seen:
                seen.add(row["turn"])
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-83f.jsonl.xz", "\n".join(boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    restored = restore_checkpoint_bytes(HengbotPolicy, CHECKPOINT.read_bytes())
    lists = {kind: [turn, [dict(row) for row in rows]]
             for kind, (turn, rows) in restored._me_device_lists.items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
