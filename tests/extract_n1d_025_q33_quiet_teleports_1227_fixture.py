"""Freeze n1-d life-025's last Quest 33: Healing and Recall scrolls gone, teleports to the death.

Source: n1-d life-025 (Zombie Magic-Eater CL50, max HP 1078) died on the quest floor at 2026-12-27
13:27:09 (turn 6818779 the last board).  Copied from the server to
C:/hengband/bot-client/jsonlog/n1d-025-q33-record/:

 * ``state.jsonl.gz``: the boards of the quest's end;
 * ``decisions-q33.jsonl.gz``: the decisions (reason and key kept, by turn);
 * ``small.tgz``, ``captures/20261227-132711-exit-no-marker/policy-state.json.gz``: the quest navigator
   and the absorbed-device lists the policy held at the death.

Only this tool reads the copies; the committed test reads the fixture.

    python tests/extract_n1d_025_q33_quiet_teleports_1227_fixture.py [copies-dir]
"""

from __future__ import annotations

import gzip
import json
import lzma
import sys
import tarfile
from pathlib import Path

COPIES = Path("C:/hengband/bot-client/jsonlog/n1d-025-q33-record")
CAPTURE = "captures/20261227-132711-exit-no-marker/policy-state.json.gz"
OUTPUT = Path(__file__).with_name("fixtures") / "n1d-025-q33-quiet-teleports-1227"
QUEST = 33
# The first 即死 board with no Healing left and the quiet landing after it; two landings of the 40%
# line chain with the cast that led to them; the quiet landings of the low-HP walk gate, 6818276
# with a sensed awake monster that ends a rest.
BOARDS = (6813787, 6813790, 6814576, 6814578, 6814581, 6818026, 6818028, 6818276, 6818279)
PRESET = 9 | lzma.PRESET_EXTREME


def _rows(stream):
    try:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue
    except EOFError:
        return


def main():
    copies = Path(sys.argv[1]) if len(sys.argv) > 1 else COPIES
    boards = {}
    with gzip.open(copies / "state.jsonl.gz", "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for raw in _rows(stream):
            if raw.get("type") == "player_turn" and raw["turn"] in BOARDS:
                boards.setdefault(raw["turn"], raw)
    with gzip.open(copies / "decisions-q33.jsonl.gz", "rt", encoding="utf-8", errors="replace") as stream:
        decisions = [{"turn": row["turn"], "reason": row["reason"], "key": row["key"]}
                     for row in _rows(stream) if row.get("turn") in BOARDS and "key" in row]
    with tarfile.open(copies / "small.tgz") as archive, gzip.open(
            archive.extractfile(CAPTURE), "rt", encoding="utf-8") as stream:
        state = json.load(stream)
    case = {"source": copies.name, "boards": [boards[turn] for turn in BOARDS], "decisions": decisions,
            "navigator": state["quest_navigators"][str(QUEST)],
            "me_device_lists": state["state"]["_me_device_lists"]}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / "case.json.xz"
    target.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False, separators=(",", ":"))
                                     .encode("utf-8", "surrogateescape"), preset=PRESET))
    sys.stdout.write(f"{target} {len(case['boards'])} boards, {len(decisions)} decisions, "
                     f"{target.stat().st_size} bytes\n")


if __name__ == "__main__":
    main()
