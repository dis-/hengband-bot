"""Extract tests/fixtures/n1a-546-ranged-kill-loop-1130/ (tests/test_n1a_546_ranged_kill_loop_1130_recorded.py).

Source: n1-a life-546's loop-detected stop of 2026-11-30 23:32:03 (Amberite Rogue CL46, Angband
58F, turn 9565878, build 92ec893b8), copied read-only from the viewing server to
C:/hengband-backups/pdca/captures/n1a-546-ranged-kill-loop-1130/:

    incident/snapshots/snapshots-current.jsonl.gz  the incident capture's snapshot ring
        (incident-captures/20261130-233159-loop-detected/snapshots; a copy of the live gzip whose
        first member is cut: decoded here from the first whole member)
    decisions-2316-on.jsonl  the life's decision rows from 23:16 (jsonlog/bot-decisions.jsonl)

Kept: from the 58F arrival (turn 9565291) to the stop, the first board of every game turn the bot
decided on, and the live decisions of those turns ([turn, reason, key, decision sequence]).

    python tests/extract_n1a_546_ranged_kill_loop_1130_fixture.py
"""
import json
import lzma
import zlib
from pathlib import Path

from support.town_arrival_fixture import PRESET

ROOT = Path("C:/hengband-backups/pdca/captures/n1a-546-ranged-kill-loop-1130")
RING = ROOT / "incident" / "snapshots" / "snapshots-current.jsonl.gz"
DECISIONS = ROOT / "decisions-2316-on.jsonl"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-ranged-kill-loop-1130"
FIRST, LAST = 9565291, 9565878  # the 58F arrival, the stop
GZIP_MAGIC = b"\x1f\x8b\x08"


def _ring_lines(data: bytes) -> list:
    """The lines of every whole gzip member from the first one on."""
    start, text = data.find(GZIP_MAGIC), []
    while 0 <= start < len(data):
        stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            text.append(stream.decompress(data[start:]))
        except zlib.error:
            start = data.find(GZIP_MAGIC, start + 1)
            continue
        start = len(data) - len(stream.unused_data) if stream.unused_data else -1
    return [line for line in b"".join(text).decode("utf-8").splitlines() if line.strip()]


def _xz(path: Path, text: str) -> None:
    path.write_bytes(lzma.compress(text.encode("utf-8"), preset=PRESET))


def main() -> None:
    live = []
    for line in DECISIONS.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if FIRST <= row["turn"] <= LAST:
            live.append([row["turn"], row["reason"], row["key"], row["decision_sequence"]])
    decided = {row[0] for row in live}
    boards, seen = [], set()
    for line in _ring_lines(RING.read_bytes()):
        try:
            turn = json.loads(line).get("turn")
        except ValueError:
            continue
        if turn in decided and turn not in seen:
            seen.add(turn)
            boards.append(line.strip())
    FIXTURE.mkdir(parents=True, exist_ok=True)
    _xz(FIXTURE / "boards.jsonl.xz", "\n".join(boards) + "\n")
    _xz(FIXTURE / "live-decisions.json.xz", json.dumps(live, ensure_ascii=False))
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()), len(boards), len(live))


if __name__ == "__main__":
    main()
