"""Extract tests/fixtures/deep-t1-rungs2-1201/ (tests/test_deep_t1_rungs2_1201_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater Lv37, HP 569, Angband 66F), stopped by the owner-halt
``loop-detected`` at 2026-12-01 05:56:35 (turn 7612189), read-only copies in
C:/hengband-backups/pdca/captures/deep-t1-rungs2-1201/ (copied from the viewing server's
~/hengbot-soak/n1-b/life-424/):

  jsonlog/snapshots/snapshots-current.jsonl.gz   the live snapshot log
  jsonlog/last-decisions.jsonl                    the 300-row ring of the last decisions
                                                  (t, r, k: turn, reason, key)
  incident-captures/20261201-055633-loop-detected/town-arrival/policy.pkl
                                                  the town-arrival checkpoint before the floor
                                                  (turn 7601324): its absorbed-power lists

Kept: the player-turn boards of the 66F floor from its arrival (7611452) to the stop board
(7612189), their live (turn, reason, key) and the lists.

    python tests/extract_deep_t1_rungs2_1201_fixture.py
"""
import gzip
import json
import lzma
from pathlib import Path

ROOT = Path("C:/hengband-backups/pdca/captures/deep-t1-rungs2-1201")
SNAPSHOTS = ROOT / "jsonlog/snapshots/snapshots-current.jsonl.gz"
DECISIONS = ROOT / "jsonlog/last-decisions.jsonl"
CHECKPOINT = ROOT / "incident-captures/20261201-055633-loop-detected/town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "deep-t1-rungs2-1201"
FIRST, LAST = 7611452, 7612189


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
    _xz(FIXTURE / "boards-66f.jsonl.xz", "\n".join(boards) + "\n")
    decided = {}
    with DECISIONS.open(encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["t"] <= LAST and row["r"] != "loop-detected":
                decided[row["t"]] = (row["t"], row["r"], row["k"])
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    restored = restore_checkpoint_bytes(HengbotPolicy, CHECKPOINT.read_bytes())
    lists = {kind: [turn, [dict(row) for row in rows]]
             for kind, (turn, rows) in restored._me_device_lists.items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
