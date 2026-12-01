"""Extract tests/fixtures/n1a-546-76f-cycle-1201/ (tests/test_n1a_546_76f_cycle_1201_recorded.py).

Source: n1-a life-546 (Rogue Lv50, HP 1129), Angband 76F, stopped by the owner-halt
``loop-detected`` at 2026-12-01 18:46:07 (turn 10716263, build bot-36b651837).  Read-only copies
in C:/hengband-backups/pdca/captures/deep-leave-walk-1201/n1a-546-76f-cycle-1846/ (copied from the
viewing server's ~/hengbot-soak/n1-a/life-546/incident-captures/20261201-184607-loop-detected/):

  snapshots/snapshots-current.jsonl.gz   the tail (16 MiB) of the live snapshot log: concatenated
                                         gzip members, cut mid-member at its start
  decision-tail.jsonl                    the decision rows of the tail
  town-arrival/policy.pkl                the town-arrival checkpoint before the dive (turn
                                         10713805): its absorbed-power lists (none for a Rogue)

Kept: the player-turn boards of the 76F floor from its arrival (10715917) to the stop board, one
per decided turn, their live (turn, reason, key) and the lists.

    python tests/extract_n1a_546_76f_cycle_1201_fixture.py
"""
import json
import lzma
from pathlib import Path
import zlib

ROOT = Path("C:/hengband-backups/pdca/captures/deep-leave-walk-1201/n1a-546-76f-cycle-1846")
SNAPSHOTS = ROOT / "snapshots/snapshots-current.jsonl.gz"
DECISIONS = ROOT / "decision-tail.jsonl"
CHECKPOINT = ROOT / "town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-76f-cycle-1201"
FIRST, LAST = 10715917, 10716263


def _xz(path, text):
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def _rows(path):
    """The JSON rows of the whole gzip members of ``path`` (its head is cut mid-member)."""
    data = path.read_bytes()
    position = data.find(b"\x1f\x8b\x08")
    chunks = []
    while 0 <= position < len(data):
        member = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            chunks.append(member.decompress(data[position:]))
        except zlib.error:
            position = data.find(b"\x1f\x8b\x08", position + 1)
            continue
        if not member.unused_data:
            break
        position = len(data) - len(member.unused_data)
    for line in b"".join(chunks).decode("utf-8", errors="replace").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def main():
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy

    FIXTURE.mkdir(parents=True, exist_ok=True)
    decided = {}
    with DECISIONS.open(encoding="utf-8", errors="replace") as source:
        for line in source:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if FIRST <= row["turn"] <= LAST and row["reason"] != "loop-detected":
                decided[row["turn"]] = (row["turn"], row["reason"], row["key"])
    boards, seen = [], set()
    for row in _rows(SNAPSHOTS):
        if (row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST
                and row["turn"] in decided and row["turn"] not in seen):
            seen.add(row["turn"])
            boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-76f.jsonl.xz", "\n".join(boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(sorted(decided.values()), ensure_ascii=False))
    restored = restore_checkpoint_bytes(HengbotPolicy, CHECKPOINT.read_bytes())
    lists = {kind: [turn, [dict(row) for row in rows]]
             for kind, (turn, rows) in getattr(restored, "_me_device_lists", {}).items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
