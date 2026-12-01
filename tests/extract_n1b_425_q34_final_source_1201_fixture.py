"""Freeze n1-b life-425's Quest 34 loop: the final source's wait repeated on [5,14] until loop-detected.

Source: n1-b life-425 (Klackon Magic-Eater Lv6, HP 112/112) on hengband.net, build bot-418f10bf4: Quest 34
taken at 2026-12-01 22:13:36, entered at 22:13:39 (turn 212253); loop-detected at turns 216663, 217510 and
218419 (incident captures 20261201-221417/221427/221434-loop-detected), each time after 29 decisions of
``quest-strategy:final-source-cleared`` '5' on [5,14]; the server then replaced the character.  Copied to
C:/hengband-backups/pdca/captures/q34-final-source-1201:

 * ``incident-captures/20261201-221417-loop-detected/town-arrival/policy.pkl``: the process's town-arrival
   checkpoint (22:13:29, turn 210695);
 * ``jsonlog/quest-plan.pkl``, ``jsonlog/map-memory.pkl``: the plan state and the remembered maps the
   process left (written at turn 217958, the first final-source-cleared board of the third run);
 * ``incident-captures/20261201-221434-loop-detected/snapshots/snapshots-current.jsonl.gz``: the boards of
   the third run (217530-218419; the file is the ring's tail, read member by member) and its ~f skill list;
 * ``jsonlog/last-decisions.jsonl``: the decisions of those boards.

    python tests/extract_n1b_425_q34_final_source_1201_fixture.py [source-dir]
"""

from __future__ import annotations

import json
import lzma
import sys
import zlib
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/hengband-backups/pdca/captures/q34-final-source-1201")
FIRST = ROOT / "incident-captures" / "20261201-221417-loop-detected"
THIRD = ROOT / "incident-captures" / "20261201-221434-loop-detected"
OUTPUT = Path(__file__).with_name("fixtures") / "n1b-425-q34-final-source-1201"
QUEST = 34
START_TURN = 217530   # the third run's first board (after the restart)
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
    boards, knowledge = {}, None
    for line in _members((THIRD / "snapshots" / "snapshots-current.jsonl.gz").read_bytes()).split(b"\n"):
        try:
            raw = json.loads(line.decode("utf-8", "surrogateescape"))
        except ValueError:
            continue
        if raw.get("type") == "knowledge" and raw["knowledge"].get("category") == "skill_exp":
            knowledge = raw
        elif (raw.get("type") == "player_turn" and raw["floor"].get("quest_id") == QUEST
              and raw["turn"] >= START_TURN):
            boards[raw["turn"]] = raw   # the last board of the turn: the one decided last
    recorded = []
    for line in (ROOT / "jsonlog" / "last-decisions.jsonl").read_bytes().split(b"\n"):
        if line.strip():
            row = json.loads(line)
            if row["t"] >= START_TURN:
                recorded.append({"turn": row["t"], "reason": row["r"], "key": row["k"], "position": row["p"]})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, source in (("policy.pkl.xz", FIRST / "town-arrival" / "policy.pkl"),
                         ("quest-plan.pkl.xz", ROOT / "jsonlog" / "quest-plan.pkl"),
                         ("map-memory.pkl.xz", ROOT / "jsonlog" / "map-memory.pkl")):
        (OUTPUT / name).write_bytes(lzma.compress(source.read_bytes(), preset=PRESET))
    (OUTPUT / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        {"source": "n1b-425-q34-final-source-1201", "boards": [boards[turn] for turn in sorted(boards)],
         "knowledge": knowledge, "recorded": recorded},
        ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{OUTPUT} {len(boards)} boards {len(recorded)} decisions\n")


if __name__ == "__main__":
    main()
