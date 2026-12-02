"""Extract tests/fixtures/n1b-426-dracolisk-death-1202/ (tests/test_n1b_426_dracolisk_death_1202_recorded.py).

Source: n1-b life-426 (Klackon Magic-Eater Lv33, HP 403, Angband 44F), dead at 2026-12-02 07:48:07
(turn 2476875) to the breaths of a dragon group (ドラコリスク's nether breath) where its emergency
teleport landed.  Read-only copies in C:/hengband-backups/pdca/captures/n1b-426-dracolisk-1202/
(copied from the viewing server's ~/hengbot-soak/n1-b/life-426/):

  20261202-074807-player-death/snapshots/snapshots-current.jsonl.gz
      the tail (16 MiB) of the live snapshot log: concatenated gzip members, cut mid-member at
      its start (``_rows`` skips to the first whole member)
  20261202-074807-player-death/decision-tail.jsonl   the decision rows of the incident capture
  20261202-074807-player-death/town-arrival/policy.pkl
      the town-arrival checkpoint before the dive (turn 2468337): its absorbed-power lists

Kept: the player-turn boards of the 44F floor from the recall arrival (2476501) to the death board
(2476875), their live (sequence, turn, reason, key, cell) and the lists.

    python tests/extract_n1b_426_dracolisk_death_1202_fixture.py
"""
import json
import lzma
from pathlib import Path
import zlib

ROOT = Path("C:/hengband-backups/pdca/captures/n1b-426-dracolisk-1202")
CAPTURE = ROOT / "20261202-074807-player-death"
SNAPSHOTS = CAPTURE / "snapshots/snapshots-current.jsonl.gz"
DECISIONS = CAPTURE / "decision-tail.jsonl"
CHECKPOINT = CAPTURE / "town-arrival/policy.pkl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-426-dracolisk-death-1202"
FIRST, LAST = 2476501, 2476875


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


def _decision_rows(path):
    with path.open(encoding="utf-8", errors="replace") as source:
        for line in source:
            try:
                yield json.loads(line)
            except ValueError:
                continue  # the capture's head is cut mid-row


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
    _xz(FIXTURE / "boards-44f.jsonl.xz", "\n".join(boards) + "\n")
    decided = []
    for row in _decision_rows(DECISIONS):
        if FIRST <= row.get("turn", -1) <= LAST:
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
