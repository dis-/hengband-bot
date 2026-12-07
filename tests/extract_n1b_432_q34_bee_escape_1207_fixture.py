"""Freeze n1-b life-432's Quest 34 stop: the placement sweep's held '5' after the killer bee left the house.

Source: n1-b life-432 (Klackon Magic-Eater, build bot-3daf181b7) on hengband.net: Quest 34 entered at turn
198867 (2026-12-07 12:36); ``quest:blocked:placement-sweep-exhausted`` '5' held from 208472 until
loop-detected, three times (incident capture 20261207-123852-loop-detected); the server then replaced the
character.  Copied to jsonlog/incidents-n1b-432-433-1207/life-432/incident-captures/20261207-123852-loop-detected:

 * ``town-arrival/policy.pkl``: the process's town-arrival checkpoint (the policy that took Q34);
 * ``snapshots/snapshots-current.jsonl.gz``: the Q34 boards of the first run (198867-209007; the file is
   the ring's tail, read member by member) and the ~f skill lists the policy asked for on them;
 * ``decision-tail.jsonl``: the decisions of those boards.

    python tests/extract_n1b_432_q34_bee_escape_1207_fixture.py [capture-dir]
"""

from __future__ import annotations

import json
import lzma
import sys
import zlib
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "C:/hengband/bot-client/jsonlog/incidents-n1b-432-433-1207/life-432/incident-captures/"
    "20261207-123852-loop-detected")
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-432-q34-bee-escape-1207"
QUEST = 34
FIRST_TURN, LAST_TURN = 198867, 209007   # the first run: entry to the loop-detected stop
PRESET = 9 | lzma.PRESET_EXTREME


def _members(data: bytes) -> bytes:
    """The gzip members of a ring tail that starts mid-member."""
    data = data[data.find(b"\x1f\x8b\x08"):]
    out = b""
    while data:
        stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            out += stream.decompress(data)
        except zlib.error:
            following = data.find(b"\x1f\x8b\x08", 1)
            if following < 0:
                break
            data = data[following:]
            continue
        data = stream.unused_data
    return out


def main():
    boards, knowledge, later = {}, None, {}
    for line in _members((ROOT / "snapshots" / "snapshots-current.jsonl.gz").read_bytes()).split(b"\n"):
        try:
            raw = json.loads(line.decode("utf-8", "surrogateescape"))
        except ValueError:
            continue
        if raw.get("type") == "knowledge" and raw["knowledge"].get("category") == "skill_exp":
            if raw.get("turn", 0) <= FIRST_TURN:
                knowledge = raw
            elif raw["turn"] <= LAST_TURN:
                later[raw["turn"]] = raw
        elif (raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST
              and FIRST_TURN <= raw["turn"] <= LAST_TURN):
            boards[raw["turn"]] = raw   # the last board of the turn: the one decided last
    recorded = {}
    for line in (ROOT / "decision-tail.jsonl").read_bytes().split(b"\n"):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        turn = row.get("turn")
        if turn is not None and FIRST_TURN <= turn <= LAST_TURN:
            recorded.setdefault(turn, {"turn": turn, "reason": row["reason"], "key": row["key"]})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "policy.pkl.xz").write_bytes(
        lzma.compress((ROOT / "town-arrival" / "policy.pkl").read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1b-432-q34-bee-escape-1207", "boards": [boards[turn] for turn in sorted(boards)],
         "knowledge": knowledge, "later_knowledge": [later[turn] for turn in sorted(later)],
         "recorded": [recorded[turn] for turn in sorted(recorded)]},
        ensure_ascii=False).encode("utf-8", "surrogateescape"), preset=PRESET))


if __name__ == "__main__":
    main()
