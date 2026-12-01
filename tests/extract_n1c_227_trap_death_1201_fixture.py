"""Extract tests/fixtures/n1c-227-trap-death-1201/ (tests/test_n1c_227_trap_death_1201_recorded.py).

Source: n1-c life-227 (Zombie Magic-Eater Lv48, HP 994, Angband 89F), dead at 2026-12-01 11:27:21
(turn 12957797) after stepping on a hidden curse trap.  Read-only copies in
C:/hengband-backups/pdca/captures/n1c-227-trap-death-1201/ (copied from the viewing server's
~/hengbot-soak/n1-c/life-227/):

  incident-captures/20261201-112721-player-death/snapshots/snapshots-current.jsonl.gz
      the tail (16 MiB) of the live snapshot log: concatenated gzip members, cut mid-member at
      its start (``_rows`` skips to the first whole member)
  jsonlog/bot-decisions.jsonl                     the decision rows of 11:23:40 - 11:27:21
  incident-captures/20261201-112721-player-death/town-arrival/policy.pkl
      the town-arrival checkpoint before the dive (turn 12915273): its absorbed-power lists

Kept: the player-turn boards of the 89F floor from its arrival (12956039) to the death board
(12957797), their live (turn, reason, key) and the lists.

    python tests/extract_n1c_227_trap_death_1201_fixture.py
"""
import json
import lzma
from pathlib import Path
import zlib

ROOT = Path("C:/hengband-backups/pdca/captures/n1c-227-trap-death-1201")
CAPTURE = ROOT / "incident-captures/20261201-112721-player-death"
SNAPSHOTS = CAPTURE / "snapshots/snapshots-current.jsonl.gz"
DECISIONS = ROOT / "jsonlog/bot-decisions.jsonl"
CHECKPOINT = CAPTURE / "town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-227-trap-death-1201"
FIRST, LAST = 12956039, 12957797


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
    for line in b"".join(chunks).decode("utf-8").splitlines():
        try:
            yield json.loads(line)
        except ValueError:
            continue


def main():
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy

    FIXTURE.mkdir(parents=True, exist_ok=True)
    boards, seen = [], set()
    for row in _rows(SNAPSHOTS):
        if row.get("type") == "player_turn" and FIRST <= row["turn"] <= LAST:
            key = (row["turn"], row["player"]["y"], row["player"]["x"], tuple(row.get("messages") or ()))
            if key not in seen:
                seen.add(key)
                boards.append(json.dumps(row, ensure_ascii=False))
    _xz(FIXTURE / "boards-89f.jsonl.xz", "\n".join(boards) + "\n")
    decided = []
    with DECISIONS.open(encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            if FIRST <= row["turn"] <= LAST:
                decided.append((row["decision_sequence"], row["turn"], row["reason"], row["key"],
                                [row["position"]["y"], row["position"]["x"]]))
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(decided, ensure_ascii=False))
    restored = restore_checkpoint_bytes(HengbotPolicy, CHECKPOINT.read_bytes())
    lists = {kind: [turn, [dict(row) for row in rows]]
             for kind, (turn, rows) in restored._me_device_lists.items()}
    _xz(FIXTURE / "me-device-lists.json.xz", json.dumps(lists, ensure_ascii=False))
    print(len(boards), len(decided), sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
