"""Extract tests/fixtures/n1b-424-kage-death-1201/ (tests/test_n1b_424_kage_death_1201_recorded.py).

Source: n1-b life-424 (Klackon Magic-Eater Lv46, HP 687, Angband 88F), dead at 2026-12-01 22:03:03
(turn 16806077) to the rocket of an 『あやしい影』 it was meleeing.  Read-only copies in
C:/hengband-backups/pdca/captures/n1b-424-kage-death-1201/ (copied from the viewing server's
~/hengbot-soak/n1-b/life-424/):

  incident-captures/20261201-220303-player-death/snapshots/snapshots-current.jsonl.gz
      the tail (16 MiB) of the live snapshot log: concatenated gzip members, cut mid-member at
      its start (``_rows`` skips to the first whole member)
  jsonlog/bot-decisions.jsonl                     the decision rows of 21:58 - 22:03:03
  incident-captures/20261201-220303-player-death/town-arrival/policy.pkl
      the town-arrival checkpoint before the dive (turn 16802132): its absorbed-power lists

Kept: the player-turn boards of the 88F floor from the first board showing the shadower (16805735,
by telepathy; the detection at 16805737 showed it among four サイバーデーモン) to the death board (16806077), their live (sequence, turn,
reason, key, cell) and the lists.  A replay of the whole floor from its arrival by the up
staircase (16802870) chose the same keys on the fight's boards, fixed and reverted.

    python tests/extract_n1b_424_kage_death_1201_fixture.py
"""
import json
import lzma
from pathlib import Path
import zlib

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-424-kage-death-1201")
CAPTURE = ROOT / "incident-captures/20261201-220303-player-death"
SNAPSHOTS = CAPTURE / "snapshots/snapshots-current.jsonl.gz"
DECISIONS = ROOT / "jsonlog/bot-decisions.jsonl"
CHECKPOINT = CAPTURE / "town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-kage-death-1201"
FIRST, LAST = 16805735, 16806077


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
    _xz(FIXTURE / "boards-88f.jsonl.xz", "\n".join(boards) + "\n")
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
